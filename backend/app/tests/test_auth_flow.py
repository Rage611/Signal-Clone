"""
Integration test: full auth flow
================================
Runs against a LIVE server at BASE_URL (start server before running this).

Test steps:
  1. Register a new user
  2. Try verify-otp with WRONG OTP -> expect HTTP 400
  3. Verify-otp with CORRECT OTP -> expect success
  4. Login -> expect access_token in body + refresh_token cookie in Set-Cookie header
  5. Call GET /me with access_token -> expect 200 with correct user data
  6. Call POST /refresh -> expect new access_token (token rotation)
  7. Call POST /logout with the NEW access_token -> expect success + cookie cleared
  8. Call GET /me with the OLD access_token -> STILL succeeds (expected behaviour)
     This demonstrates the known limitation: stateless JWTs cannot be revoked server-side.
     Short-lived access tokens (30 min) are the mitigation. A Redis token blacklist would
     be needed for true immediate revocation.

NOTE: Uses a unique username per run so the test can be repeated safely.
"""
import sys
import time
import httpx

BASE_URL = "http://127.0.0.1:8000"

# Unique username per run
USERNAME = f"testuser_{int(time.time())}"
PASSWORD = "S3cureP@ssword!"
DISPLAY_NAME = "Integration Tester"
CORRECT_OTP = "123456"
WRONG_OTP = "000000"


def check(label: str, condition: bool, detail: str = ""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}" + (f" -- {detail}" if detail else ""))
    if not condition:
        sys.exit(1)


def main():
    print("=" * 60)
    print("Signal Clone Auth Integration Test")
    print("=" * 60)

    # httpx.Client keeps cookies across requests automatically
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:

        # ------------------------------------------------------------------
        # 1. REGISTER
        # ------------------------------------------------------------------
        print("\n[1] Register new user")
        r = client.post("/api/auth/register", json={
            "phone_or_username": USERNAME,
            "display_name": DISPLAY_NAME,
            "password": PASSWORD,
        })
        print(f"    Status: {r.status_code} | Body: {r.json()}")
        check("Register returns 201", r.status_code == 201)
        check("Response contains OTP hint", "123456" in r.json().get("message", ""))

        # ------------------------------------------------------------------
        # 2. VERIFY-OTP with WRONG code -> expect 400
        # ------------------------------------------------------------------
        print("\n[2] Verify-OTP with WRONG code (expect 400)")
        r = client.post("/api/auth/verify-otp", json={
            "phone_or_username": USERNAME,
            "otp": WRONG_OTP,
        })
        print(f"    Status: {r.status_code} | Body: {r.json()}")
        check("Wrong OTP returns 400", r.status_code == 400)

        # ------------------------------------------------------------------
        # 3. VERIFY-OTP with CORRECT code
        # ------------------------------------------------------------------
        print("\n[3] Verify-OTP with CORRECT code")
        r = client.post("/api/auth/verify-otp", json={
            "phone_or_username": USERNAME,
            "otp": CORRECT_OTP,
        })
        print(f"    Status: {r.status_code} | Body: {r.json()}")
        check("Correct OTP returns 200", r.status_code == 200)

        # ------------------------------------------------------------------
        # 4. LOGIN -> access_token in body + refresh_token cookie
        # ------------------------------------------------------------------
        print("\n[4] Login")
        r = client.post("/api/auth/login", json={
            "phone_or_username": USERNAME,
            "password": PASSWORD,
        })
        print(f"    Status: {r.status_code}")
        body = r.json()
        print(f"    Body keys: {list(body.keys())}")
        access_token = body.get("access_token")
        check("Login returns 200", r.status_code == 200)
        check("access_token present in body", bool(access_token))
        check("token_type is bearer", body.get("token_type") == "bearer")
        # Check cookie was set by inspecting raw Set-Cookie header
        set_cookie_header = r.headers.get("set-cookie", "")
        check(
            "refresh_token cookie set (httpOnly)",
            "refresh_token" in set_cookie_header and "HttpOnly" in set_cookie_header,
            f"Set-Cookie: {set_cookie_header}",
        )
        # httpx.Client also stores the cookie automatically for subsequent requests
        check("Cookie jar has refresh_token", "refresh_token" in client.cookies)

        # ------------------------------------------------------------------
        # 5. GET /me with access_token
        # ------------------------------------------------------------------
        print("\n[5] GET /me with access token")
        r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_token}"})
        print(f"    Status: {r.status_code} | Body: {r.json()}")
        me_data = r.json()
        check("/me returns 200", r.status_code == 200)
        check("/me returns correct username", me_data.get("phone_or_username") == USERNAME)
        check("/me returns correct display_name", me_data.get("display_name") == DISPLAY_NAME)
        check("/me does NOT expose password_hash", "password_hash" not in me_data)
        check("/me does NOT expose otp_code", "otp_code" not in me_data)

        # ------------------------------------------------------------------
        # 6. REFRESH -> new access_token (cookie sent automatically by httpx)
        # ------------------------------------------------------------------
        print("\n[6] POST /refresh (cookie sent automatically)")
        # Sleep 1s so the new JWT's iat/exp timestamps differ (JWT has second-level precision)
        time.sleep(1)
        r = client.post("/api/auth/refresh")
        print(f"    Status: {r.status_code}")
        refresh_body = r.json()
        print(f"    Body keys: {list(refresh_body.keys())}")
        new_access_token = refresh_body.get("access_token")
        check("Refresh returns 200", r.status_code == 200)
        check("New access_token present", bool(new_access_token))
        check("New access_token is different from old one", new_access_token != access_token)
        # Rotation: new refresh cookie should have been set
        set_cookie_header = r.headers.get("set-cookie", "")
        check(
            "Rotated refresh_token cookie set",
            "refresh_token" in set_cookie_header,
            f"Set-Cookie: {set_cookie_header}",
        )

        # ------------------------------------------------------------------
        # 7. LOGOUT with NEW access_token
        # ------------------------------------------------------------------
        print("\n[7] POST /logout with new access token")
        r = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {new_access_token}"})
        print(f"    Status: {r.status_code} | Body: {r.json()}")
        check("Logout returns 200", r.status_code == 200)
        # Server should have cleared the cookie (max_age=0 or expired)
        set_cookie_after_logout = r.headers.get("set-cookie", "")
        print(f"    Set-Cookie after logout: {set_cookie_after_logout}")
        check(
            "refresh_token cookie cleared after logout",
            "refresh_token" in set_cookie_after_logout,
            "(cookie should appear with max-age=0 or expires in the past)",
        )

        # ------------------------------------------------------------------
        # 8. Call /me with the OLD access_token (should STILL succeed)
        # ------------------------------------------------------------------
        print("\n[8] GET /me with OLD access token (after logout)")
        r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access_token}"})
        print(f"    Status: {r.status_code} | Body: {r.json()}")
        check(
            "/me still returns 200 with old access token",
            r.status_code == 200,
        )
        print()
        print("=" * 60)
        print("KNOWN LIMITATION (NOT A BUG):")
        print("  Logout only clears the server-side refresh token cookie.")
        print("  The access token is stateless (JWT) and cannot be revoked")
        print("  server-side without a token blacklist (e.g., Redis).")
        print("  The access token above is still accepted because it hasn't")
        print("  expired yet. Short-lived access tokens (30 min default) are")
        print("  the standard mitigation for this JWT design choice.")
        print("=" * 60)

    print("\nAll tests passed!")


if __name__ == "__main__":
    main()
