import asyncio
from sqlalchemy import inspect
from app.db.session import engine


def inspect_schema(connection):
    inspector = inspect(connection)
    tables = inspector.get_table_names()
    print("=== DATABASE SCHEMA VERIFICATION ===")
    print(f"[OK] Found {len(tables)} tables in database: {', '.join(sorted(tables))}\n")

    for table_name in sorted(tables):
        if table_name == "alembic_version":
            continue
        print(f"--- Table: {table_name} ---")
        columns = inspector.get_columns(table_name)
        pk = inspector.get_pk_constraint(table_name).get("constrained_columns", [])
        fks = inspector.get_foreign_keys(table_name)

        for col in columns:
            col_name = col["name"]
            col_type = str(col["type"])
            nullable = "NULL" if col["nullable"] else "NOT NULL"
            is_pk = " [PK]" if col_name in pk else ""
            fk_info = ""
            for fk in fks:
                if col_name in fk["constrained_columns"]:
                    idx = fk["constrained_columns"].index(col_name)
                    ref_col = f"{fk['referred_table']}.{fk['referred_columns'][idx]}"
                    ondelete = f" ON DELETE {fk.get('options', {}).get('ondelete')}" if fk.get("options", {}).get("ondelete") else ""
                    fk_info = f" -> FK({ref_col}{ondelete})"
            print(f"  - {col_name:<22} {col_type:<20} {nullable:<8}{is_pk}{fk_info}")
        print()


async def main():
    async with engine.connect() as conn:
        await conn.run_sync(inspect_schema)
    await engine.dispose()
    print("[OK] Schema verification completed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
