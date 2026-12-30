export type ModuleState = "working" | "partial" | "planned";

export interface FlowModule {
  id: string;
  name: string;
  short: string;
  x: number;
  y: number;
  state: ModuleState;
  does: string;
  today: string;
  code: string;
}

export const STATE_LABEL: Record<ModuleState, string> = {
  working: "Working",
  partial: "Partly working",
  planned: "Not built yet",
};

export const MODULES: FlowModule[] = [
  { id: "uploads", name: "Uploads & notes", short: "What you add", x: 105, y: 170, state: "working",
    does: "Takes files and text you add by hand.", today: "Upload API only. Files now come from your folders.",
    code: "api/forge_upload.py, api/nexus_knowledge.py" },
  { id: "watchdog", name: "Watchdog", short: "Your folders", x: 105, y: 300, state: "partial",
    does: "Lists files in folders you choose and loads one only when you approve.",
    today: "List, preview, load and release work. Ask searches your folders and offers matching files. It does not watch for changes on its own.",
    code: "app/watchdog/, api/watchdog_files.py" },
  { id: "webwatchdog", name: "WebWatchdog", short: "Notes, mail, calendar", x: 105, y: 50, state: "planned",
    does: "Will do the same for Notion, Gmail and Calendar.", today: "Skeleton only. Nothing is connected.",
    code: "app/webwatchdog/" },
  { id: "you", name: "You", short: "This screen", x: 105, y: 450, state: "working",
    does: "Add, approve and ask.", today: "Everything starts from something you do.", code: "frontend/" },
  { id: "forge", name: "Forge", short: "Split and categorise", x: 350, y: 120, state: "working",
    does: "Extracts text, cuts it into chunks and asks for a summary and topics.",
    today: "Chunks of 512 words. A cut never falls inside a sensitive value.", code: "app/services/forge/" },
  { id: "store", name: "Local database", short: "Text and vectors", x: 350, y: 320, state: "working",
    does: "Keeps your original text and the vectors, on this computer.",
    today: "PostgreSQL with pgvector. The MySQL split is not built.", code: "app/models/" },
  { id: "vision", name: "Vision", short: "Masks before sending", x: 620, y: 200, state: "partial",
    does: "The check everything passes before it leaves your computer.",
    today: "Masks cards, accounts, passwords, codes, keys, IDs, emails and phones. Never-send folders work. Names and addresses are not masked.",
    code: "app/vision/" },
  { id: "openai", name: "OpenAI", short: "Outside your computer", x: 885, y: 200, state: "working",
    does: "Turns text into vectors, categorises and writes answers.",
    today: "Sees masked text only. No usage limit yet.", code: "services/llm.py, services/embeddings.py" },
  { id: "orion", name: "Orion", short: "Search", x: 885, y: 340, state: "working",
    does: "Finds the passages that fit a question.", today: "Search by meaning, or by words.",
    code: "services/orion.py" },
  { id: "helios", name: "Helios", short: "Answers", x: 620, y: 450, state: "partial",
    does: "Puts the passages together with your question and returns the answer.",
    today: "Cites sources. Chats are not saved.", code: "services/helios.py" },
];

export const EDGES: [string, string][] = [
  ["you", "watchdog"], ["you", "helios"], ["uploads", "forge"], ["watchdog", "forge"],
  ["webwatchdog", "forge"], ["forge", "vision"], ["vision", "openai"], ["forge", "store"], ["orion", "vision"],
  ["helios", "watchdog"],
  ["store", "orion"], ["orion", "helios"], ["helios", "vision"],
];
