export default async function ConversationPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  return (
    <div className="flex h-full items-center justify-center p-8">
      <h2 className="text-xl font-semibold">Conversation {id}</h2>
    </div>
  );
}
