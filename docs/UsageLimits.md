# OpenAI usage limits

OpenAI is the only model provider. Theoker limits its own use of the API key. **Design, not built:**
today there is no limit.

## Limits (starting values, set in `.env`)

| Limit | Start with |
|---|---|
| Chat and enrichment tokens per day | 200,000 |
| Chat and enrichment tokens per month | 3,000,000 |
| Embedding tokens per month | 5,000,000 |
| Tokens in one answer | 1,000 |
| Context per question | 8,000 |

## How it works

1. Every OpenAI call goes through `services/llm.py` or `services/embeddings.py`. Both check the
   limit before calling and record the tokens OpenAI reports after.
2. Usage is stored in one table (`usage_log`: time, purpose, model, input tokens, output tokens), so
   it survives restarts.
3. The app shows today's and this month's use, and warns at 80%.

## When a limit is reached

| Work | What happens |
|---|---|
| Chat | Refused with a message saying which limit and when it resets |
| Loading or ingesting files | Waits in the queue; nothing is lost |
| Search by meaning | Falls back to keyword search |

Watchdog loads count against the same limits, so automatic loading cannot run up a bill on its own.
