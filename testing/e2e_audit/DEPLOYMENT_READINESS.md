# Deployment readiness

| Environment | Assessment |
|---|---|
| Academic demonstration | PARTIAL. Use measured PDF workflows and disclose external answering and accuracy limits. |
| Local personal use | PARTIAL. Use citations to verify important answers and treat unresolved claims as unresolved. |
| Public beta | FAIL. External acceptance and reliability gates remain open. |
| Production | FAIL. Security and operational checks are incomplete. |

React production build and isolated API/proxy communication were exercised. Compose defines FastAPI, web proxy, Ollama and a durable SQLite volume. Docker availability is recorded in [environment.json](evidence/environment.json); container restart and clean deployment are BLOCKED when Docker is unavailable. Kubernetes is NOT IMPLEMENTED in the inspected checkout.
