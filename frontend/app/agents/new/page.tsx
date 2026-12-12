import AgentForm from "../AgentForm";

export default async function NewAgentPage({ searchParams }: { searchParams: Promise<{ template?: string }> }) {
  const { template } = await searchParams;
  return (
    <div>
      <h1 className="mb-6 text-3xl font-bold tracking-tight">New agent</h1>
      <AgentForm templateId={template} />
    </div>
  );
}
