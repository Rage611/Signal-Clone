export default function ChatLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex h-screen w-full overflow-hidden bg-background">
      {/* Sidebar / Left Pane */}
      <div className="w-80 flex-shrink-0 border-r border-border p-4">
        {/* Empty sidebar div shell */}
      </div>

      {/* Main Content / Right Pane */}
      <div className="flex-1 flex flex-col min-w-0 border-l border-border">
        {children}
      </div>
    </div>
  );
}
