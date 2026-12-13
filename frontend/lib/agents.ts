// Mirrors ALLOWED_TOOLS in backend/agents/schemas.py
export const TOOLS = [
  { id: "web_search", label: "Web Search", hint: "Search the web for information" },
  { id: "calculator", label: "Calculator", hint: "Maths and KPI calculations" },
  { id: "csv_reader", label: "CSV Reader", hint: "Read and sum up uploaded CSV files" },
  { id: "code", label: "Code Execution", hint: "Run Python code in a sandbox" },
  { id: "resume_parser", label: "Resume Reader", hint: "Split an uploaded resume into sections and skills" },
  { id: "jd_matcher", label: "Job Match", hint: "Compare a resume with a job description" },
  { id: "resume_export", label: "Resume Export", hint: "Save a tailored resume as a Word file" },
  { id: "question_bank", label: "Interview Questions", hint: "Practice questions with key points" },
  { id: "answer_scorer", label: "Answer Scorer", hint: "Score an interview answer out of 10" },
  { id: "web_fetch", label: "Web Page Reader", hint: "Read a job post or company page" },
  { id: "test_runner", label: "Test Runner", hint: "Run a coding solution against test cases" },
  { id: "code_linter", label: "Code Checker", hint: "Find bugs and style issues without running code" },
  { id: "github_reader", label: "GitHub Reader", hint: "Read a public GitHub repository" },
  { id: "queue_email", label: "Email to list (Outbox)", hint: "Write a marketing email; it waits for your approval" },
  { id: "document_reader", label: "Document Reader", hint: "Read an uploaded PDF, Word or text file" },
  { id: "pdf_export", label: "Save as PDF", hint: "Save a summary or report as a PDF to download" },
  { id: "code_file", label: "Save code file", hint: "Save code as a file to download (never run)" },
  { id: "ask_agent", label: "Ask another agent", hint: "Give part of the task to one of your other agents" },
] as const;

export type ToolName = (typeof TOOLS)[number]["id"];
export type PermissionMode = "auto" | "ask" | "blocked";

export const MODES: { id: PermissionMode; label: string }[] = [
  { id: "auto", label: "Auto" },
  { id: "ask", label: "Ask first" },
  { id: "blocked", label: "Blocked" },
];

// Risky tools (they run code or write files) ask for approval unless the user changes it.
// Mirrors DEFAULT_MODES in backend/approval/policy.py
const ASK_FIRST: readonly ToolName[] = ["code", "test_runner", "resume_export", "pdf_export", "code_file"];
export const defaultMode = (tool: ToolName): PermissionMode =>
  ASK_FIRST.includes(tool) ? "ask" : "auto";

export type Agent = {
  id: number;
  name: string;
  instructions: string;
  tools: string[];
  permissions: Record<string, string>;
  schedule: string | null;
};

export type AgentInput = Omit<Agent, "id">;

export const toolLabel = (id: string) =>
  id === "self_check" ? "Self-check" : TOOLS.find((t) => t.id === id)?.label ?? id;

// Ready-made agents from GET /agent-templates. They only fill the New agent form.
export type AgentTemplate = {
  id: string;
  name: string;
  summary: string;
  instructions: string;
  tools: Record<string, PermissionMode>;
  starter: string;
};

export type TemplateList = { templates: AgentTemplate[]; disabled_tools: string[] };
