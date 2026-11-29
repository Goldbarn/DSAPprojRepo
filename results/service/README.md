# Service demonstration

`scripts/service_demo.py` writes `demo.json`. It starts the real HTTP server with a throwaway key and database, runs the client against it, and records each response:

| Step | Expected |
| --- | --- |
| Unknown token calls detect | `401` |
| Auditor calls detect | `403` |
| Submitter calls audit | `403` |
| Submitter sends 20 detect requests | `200` |
| Submitter sends request 21 | `429` |
| Service restarts, submitter sends again | `429`: the count survived the restart |
| Auditor reads the request log | `200` |

`request_log` is the auditor's view of the log. It has no passage text, and in binary mode no scores or word counts. No tokens are saved.
