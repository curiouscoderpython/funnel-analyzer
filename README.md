# Funnel Drop-off Analyzer

A command-line tool that analyzes patient and user onboarding funnels, identifies friction points, and generates AI-powered recommendations — powered by Claude (Anthropic).

Built as a practical PM tool for understanding where users abandon onboarding flows and what to do about it. Powered by Groq (Llama 3.3 70B) — free, no credit card required.

---

## What It Does

1. **Loads** your funnel data from a CSV file
2. **Computes** step-over-step drop-off rates and flags HIGH / SEVERE friction points
3. **Generates** a visual funnel chart (saved as PNG)
4. **Calls Claude** to produce a full analysis report including:
   - Executive summary
   - Friction point breakdown with root cause analysis
   - Concrete, prioritized fixes with effort estimates
   - Quick wins (shippable in < 2 weeks)
   - A/B test roadmap

---

## Example Output

```
🔍 Funnel Drop-off Analyzer
========================================

[1/4] Loading CSV...
  Loaded 10 funnel steps, 10,000 users at top

[2/4] Computing metrics...
  Found 2 SEVERE and 3 HIGH friction steps

[3/4] Generating chart...
  Chart saved → sample_funnel_chart.png

[4/4] Running AI analysis...
  Calling Claude API for analysis...
  Report saved → sample_funnel_report.md

========================================
✅ Analysis complete!
   Overall conversion:  490 / 10,000 = 4.9%
   Biggest drop-off:    Insurance Check (40.0%)
   Chart  → sample_funnel_chart.png
   Report → sample_funnel_report.md
========================================
```

---

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/funnel-analyzer.git
cd funnel-analyzer
pip install -r requirements.txt
```

You'll need a free [Groq API key](https://console.groq.com) — no credit card required.

---

## Usage

```bash
python analyze_funnel.py --file your_funnel.csv --api-key YOUR_GROQ_KEY
```

Or set your key as an environment variable:

```bash
export GROQ_API_KEY=YOUR_GROQ_KEY
python analyze_funnel.py --file your_funnel.csv
```

### Options

| Flag | Description | Default |
|------|-------------|---------|
| `--file` | Path to your CSV file | required |
| `--api-key` | Groq API key | env var fallback |
| `--out-dir` | Where to save chart + report | current directory |

---

## CSV Format

Your CSV needs at minimum two columns:

| Column | Required | Description |
|--------|----------|-------------|
| `step` | ✅ | Name of the funnel step |
| `users` | ✅ | Number of users who reached this step |
| `description` | optional | What happens at this step (improves AI analysis) |

### Example

```csv
step,users,description
Landing Page,10000,User arrives from ad or organic search
Sign Up,6200,User creates an account
Email Verification,4800,User verifies their email
Profile Setup,3500,User completes health intake form
Insurance Check,2100,User submits payment details
Doctor Consultation Booking,1400,User books a consultation slot
Consultation Completed,950,User completes consultation with doctor
Prescription Issued,820,User receives a prescription
Pharmacy Selection,640,User selects pharmacy and delivery address
First Treatment Received,490,User receives first treatment
```

A `sample_funnel.csv` is included to get you started.

---

## Output Files

| File | Description |
|------|-------------|
| `*_chart.png` | Visual funnel with drop-off rates, color-coded by severity |
| `*_report.md` | Full markdown report with AI analysis and recommendations |

### Severity thresholds

| Level | Drop-off % |
|-------|------------|
| 🟢 OK | < 25% |
| 🟡 HIGH | ≥ 25% |
| 🔴 SEVERE | ≥ 40% |

---

## Requirements

- Python 3.8+
- `requests`
- `pandas`
- `matplotlib`

```
requests>=2.28.0
pandas>=1.5.0
matplotlib>=3.6.0
```

---

## Why I Built This

Onboarding drop-off is one of the highest-leverage problems in any product — especially in healthtech where a user abandoning the funnel doesn't just hurt revenue, it means they don't get care. This tool was built to make funnel diagnosis faster: instead of manually eyeballing conversion tables, you get a structured, opinionated analysis in under a minute.

---

## License

MIT
