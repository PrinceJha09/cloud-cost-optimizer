# AI-Powered Cloud Cost Optimizer

A menu-driven command line tool. You describe a project in plain English, and an LLM:

1. extracts a structured project profile,
2. generates a realistic synthetic cloud bill that fits your budget,
3. recommends ways to cut the cost across AWS, Azure, GCP and open-source options.

## Requirements

- Python 3.10 or newer
- An API key for an OpenAI-compatible LLM API. The default is [Groq](https://console.groq.com/keys).

## Setup

Run these commands in the project folder.

**Windows**

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then open `.env` and replace `your_api_key_here` with your key:

```
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=your_api_key_here
LLM_MODEL=openai/gpt-oss-20b
LLM_REASONING_EFFORT=low
LLM_TIMEOUT_SECONDS=20
LLM_TEMPERATURE=0.1
DATA_DIR=data
```

| Setting | Meaning |
| --- | --- |
| `LLM_BASE_URL` | Address of the API |
| `LLM_API_KEY` | Your key for that API |
| `LLM_MODEL` | Model used for all three LLM steps |
| `LLM_REASONING_EFFORT` | `low`, `medium` or `high`. Leave empty for models without reasoning |
| `LLM_TIMEOUT_SECONDS` | How long to wait for one answer |
| `LLM_TEMPERATURE` | 0 is the most predictable, higher values are more varied |
| `DATA_DIR` | Folder for the generated files |

Groq limits the number of tokens per minute. When the limit is reached, the tool waits for the time
Groq asks for and then continues, so an analysis can pause for up to a minute or so.

### Using Hugging Face instead

Any OpenAI-compatible API works. For Hugging Face, create a
[token](https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained)
with the "Make calls to Inference Providers" permission and change these values. Hugging Face
[charges for inference](https://huggingface.co/docs/inference-providers/en/pricing).

```
LLM_BASE_URL=https://router.huggingface.co/v1
LLM_API_KEY=hf_your_token
LLM_MODEL=meta-llama/Llama-3.1-8B-Instruct
LLM_REASONING_EFFORT=
LLM_TIMEOUT_SECONDS=120
```

## Run

```
python cost_optimizer.py
```

```
=== AI-Powered Cloud Cost Optimizer ===
1. Enter a new project description
2. Run Complete Cost Analysis
3. View Recommendations
4. Export Report
5. Exit
```

1. Choose **1** and describe the project, including the **monthly budget**. Type `END` on its own
   line to finish.
2. Choose **2** to run all three steps.
3. Choose **3** to read the report.
4. 4. Choose **4** to export it. Press Enter for the HTML dashboard, or enter a path ending in `.html`, `.txt` (readable text) or `.json` (data).

Example description:

```
We are building a food delivery app for 10,000 users per month.
Budget: ₹50,000 per month.
Tech stack: Node.js backend, PostgreSQL database, object storage for images, monitoring, and basic analytics.
Non-functional requirements: scalability, cost efficiency, uptime monitoring.
END
```

## HTML dashboard

Option 4 creates one HTML file that opens in any browser and works offline. It shows the key
figures, a cost chart, every recommendation and the billing records. Click a service in the chart to
see only its recommendations, and tick savings on or off to see the new monthly cost.

![HTML dashboard for the sample project](docs/dashboard.png)


## Files it creates

Everything is written to the `DATA_DIR` folder (`data/` by default, which Git ignores).

| File | Content |
| --- | --- |
| `project_description.txt` | The text you entered |
| `project_profile.json` | Name, budget, tech stack and non-functional requirements |
| `mock_billing.json` | 12-20 billing records for one month |
| `cost_optimization_report.json` | Totals, budget variance, 6-10 recommendations and a summary |

Entering a new description or starting a new analysis removes the previous generated files.

The [`samples/`](samples) folder has one example of each file from a complete run
with Llama 3.1 8B Instruct on a local server.

## How it works

```
project_description.txt -> [LLM] -> project_profile.json
project_profile.json    -> [LLM] -> mock_billing.json
profile + billing       -> [Python totals + LLM recommendations] -> cost_optimization_report.json
```

Source files are grouped by purpose:

```
cloud-cost-optimizer/
├── cost_optimizer.py            Starts the program
├── optimizer/
│   ├── cli/                     What the user sees
│   │   ├── menu.py              Menu and user input
│   │   ├── html_report.py       Formats the report as an HTML dashboard
│   │   ├── html_report.css      Styles of the dashboard
│   │   ├── html_report.js       Makes the dashboard interactive
│   │   └── report_view.py       Formats the report as text
│   ├── steps/                   The three analysis steps
│   │   ├── pipeline.py          Runs the steps in order and saves the files
│   │   ├── profile_extractor.py Step 1: project profile
│   │   ├── billing_generator.py Step 2: synthetic billing
│   │   └── cost_analyzer.py     Step 3: cost analysis and recommendations
│   ├── llm/                     Everything about the LLM
│   │   ├── llm_client.py        Calls the LLM and parses its JSON reply
│   │   └── checks.py            Helpers for checking LLM data
│   └── common/                  Used by all other folders
│       ├── config.py            `.env` settings and file paths
│       ├── storage.py           Reads and writes files
│       └── errors.py            The error type shown to the user
├── tests/
│   ├── conftest.py              Fake LLM used by all tests
│   ├── test_profile_extractor.py  Tests for step 1
│   ├── test_billing_generator.py  Tests for step 2
│   ├── test_cost_analyzer.py    Tests for the cost calculations
│   ├── test_recommendations.py  Tests for the recommendation checks
│   ├── test_full_run.py         Tests from the menu to the JSON files
│   ├── test_prompt_retry.py     Tests for the retry with stricter instructions
│   └── test_html_report.py      Tests for the HTML dashboard
├── docs/
│   └── dashboard.png            Screenshot used in this README
├── samples/                     Example input and output files
├── .env.example                 Template for your settings
├── pytest.ini                   Test settings
├── requirements.txt             Packages to run the tool
└── requirements-dev.txt         Also installs pytest, to run the tests
```

Details worth knowing:

- The profile, billing and recommendations come only from the LLM. The totals are calculated in
  Python, because LLMs are unreliable at arithmetic.
- A service is "high cost", and a recommendation is "high impact", when it covers more than 25% of
  the total monthly cost.
- Incomplete recommendations are left out, and so are those that contradict the bill: for a
  service that is not billed, or saving more than the service costs. At least 6 must remain.
- Savings can overlap, so the total counts at most the full cost of each service.
- Billing is synthetic. The prices are estimates by the LLM, not real quotes.
- If a reply from the LLM is not usable, the tool asks again up to 2 times per step. It tells the LLM what was wrong and adds stricter instructions.

## Testing

### Automated tests

With the virtual environment active:

```
pip install -r requirements-dev.txt
pytest
```

A fake LLM gives prepared replies, so the tests need no API key, make no LLM calls and give the same
result every time.

| Requirement | Test file |
| --- | --- |
| Profile: a missing budget or an invalid LLM reply gives a clear error | `test_profile_extractor.py` |
| Billing: 12-20 records across compute, database, storage, networking and monitoring | `test_billing_generator.py` |
| Costs: totals per service, budget comparison and savings cap | `test_cost_analyzer.py` |
| Recommendations: 6-10, covering AWS, Azure, GCP and an open-source or free-tier option | `test_recommendations.py` |
| Full run: from the description in the menu to the three JSON files | `test_full_run.py` |
| HTML dashboard and its export | `test_html_report.py` |
| Retry: an unusable reply is requested again with stricter instructions | `test_prompt_retry.py` |

### Manual runs with the real LLM

The automated tests cannot show how good the answers of a real LLM are. To check that, add your API
key to `.env`, run `python cost_optimizer.py` and try these descriptions with options 1, 2 and 3:

| Description | What to check |
| --- | --- |
| Food delivery app for 10,000 users per month. Budget: ₹50,000 per month. Node.js, PostgreSQL, object storage for images, monitoring. | The profile has the right budget and technologies. The bill uses generic service names. |
| Online learning platform with video lessons, hosted on AWS. Budget: ₹80,000 per month. React, Django, MySQL. | The bill uses AWS service names and fits the project. The recommendations make sense for it. |
| Photo sharing app with a React frontend and a Python backend. (no budget) | The tool says that no monthly budget was found. |


## Troubleshooting

| Message | What to do |
| --- | --- |
| `LLM_API_KEY is not set` | Create `.env` from `.env.example` and add your key |
| `The LLM request failed (401)` or `(403)` | Check the key |
| `The LLM request failed (429)` | The rate limit was reached. Try again later |
| `The LLM took too long to answer` | Raise `LLM_TIMEOUT_SECONDS` |
| `Invalid LLM response` or `did not return valid JSON` | The tool retries twice by itself. If it still fails, choose option 2 again |
| `No monthly budget was found` | Enter the description again and include the budget |

## Tools Used

- **Python 3.12**, **`huggingface_hub`**, **`python-dotenv`** — Core application runtime, Hugging Face client for LLM integration, and environment variable management.
- **`pytest`**: automated tests for all project requirements.
- **Groq API** (`openai/gpt-oss-20b`) — Default LLM for AI-powered profile analysis, cloud cost estimation, and optimization recommendations.
- **Meta Llama 3.1 8B Instruct** — Used to generate the sample profile, billing and report in `samples/`.
- **Claude (Anthropic AI Assistant)** — Used as a coding assistant at various stages of development for debugging, prompt refinements, implementation approaches, and improving code quality and documentation.
