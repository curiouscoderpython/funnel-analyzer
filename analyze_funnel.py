#!/usr/bin/env python3
"""
Funnel Drop-off Analyzer
------------------------
Analyzes patient/user onboarding funnel data from a CSV file,
identifies friction points, and generates AI-powered fix recommendations.

Usage:
    python analyze_funnel.py --file your_funnel.csv --api-key YOUR_ANTHROPIC_KEY

CSV format (required columns):
    step        - Name of the funnel step
    users       - Number of users who reached this step
    description - (optional) What happens at this step
"""

import argparse
import csv
import json
import os
import sys
import textwrap
from datetime import datetime
from pathlib import Path

import requests
import matplotlib
matplotlib.use("Agg")  # non-interactive backend for terminal use
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import pandas as pd


# ── Constants ──────────────────────────────────────────────────────────────────

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODEL   = "claude-opus-4-20250514"
HIGH_DROP_THRESHOLD = 25   # % drop-off that flags a step as high friction
SEVERE_DROP_THRESHOLD = 40 # % drop-off that flags a step as severe friction

COLOR_OK      = "#4CAF50"
COLOR_HIGH    = "#FF9800"
COLOR_SEVERE  = "#F44336"
COLOR_BAR     = "#2563EB"
COLOR_BG      = "#F8FAFC"
COLOR_GRID    = "#E2E8F0"


# ── Data Loading ───────────────────────────────────────────────────────────────

def load_csv(filepath: str) -> pd.DataFrame:
    """Load and validate the funnel CSV file."""
    path = Path(filepath)
    if not path.exists():
        sys.exit(f"[ERROR] File not found: {filepath}")
    if path.suffix.lower() != ".csv":
        sys.exit(f"[ERROR] Expected a .csv file, got: {path.suffix}")

    try:
        df = pd.read_csv(filepath)
    except Exception as e:
        sys.exit(f"[ERROR] Could not read CSV: {e}")

    df.columns = df.columns.str.strip().str.lower()

    if "step" not in df.columns or "users" not in df.columns:
        sys.exit('[ERROR] CSV must have at least "step" and "users" columns.')

    df["step"]  = df["step"].astype(str).str.strip()
    df["users"] = pd.to_numeric(df["users"], errors="coerce")

    if df["users"].isna().any():
        bad = df[df["users"].isna()]["step"].tolist()
        sys.exit(f"[ERROR] Non-numeric user counts in rows: {bad}")

    df["users"] = df["users"].astype(int)

    if "description" not in df.columns:
        df["description"] = ""
    else:
        df["description"] = df["description"].fillna("").astype(str).str.strip()

    return df.reset_index(drop=True)


# ── Metric Calculation ─────────────────────────────────────────────────────────

def compute_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Add drop-off rate, cumulative conversion, and severity columns."""
    df = df.copy()
    top = df["users"].iloc[0]

    drop_pct = [0.0]  # first step has no prior step
    for i in range(1, len(df)):
        prev = df["users"].iloc[i - 1]
        curr = df["users"].iloc[i]
        pct  = ((prev - curr) / prev * 100) if prev > 0 else 0.0
        drop_pct.append(round(pct, 1))

    df["drop_pct"]      = drop_pct
    df["drop_users"]    = [0] + [
        df["users"].iloc[i - 1] - df["users"].iloc[i]
        for i in range(1, len(df))
    ]
    df["conv_from_top"] = (df["users"] / top * 100).round(1)

    def severity(p):
        if p >= SEVERE_DROP_THRESHOLD: return "severe"
        if p >= HIGH_DROP_THRESHOLD:   return "high"
        return "ok"

    df["severity"] = df["drop_pct"].apply(severity)
    return df


# ── Chart Generation ───────────────────────────────────────────────────────────

def generate_chart(df: pd.DataFrame, output_path: str):
    """Save a funnel bar chart with drop-off annotations."""
    fig, axes = plt.subplots(1, 2, figsize=(16, max(6, len(df) * 0.8)),
                             facecolor=COLOR_BG)
    fig.suptitle("Onboarding Funnel Analysis", fontsize=16, fontweight="bold",
                 color="#1A1A2E", y=1.01)

    # ── Left: Funnel bars ──
    ax1 = axes[0]
    ax1.set_facecolor(COLOR_BG)

    labels  = df["step"].tolist()
    users   = df["users"].tolist()
    colors  = [COLOR_SEVERE if s == "severe" else
               COLOR_HIGH   if s == "high"   else
               COLOR_BAR    for s in df["severity"]]

    bars = ax1.barh(range(len(labels)), users, color=colors,
                    height=0.6, edgecolor="white", linewidth=0.5)

    ax1.set_yticks(range(len(labels)))
    ax1.set_yticklabels(labels, fontsize=10)
    ax1.invert_yaxis()
    ax1.set_xlabel("Users", fontsize=10, color="#6B7280")
    ax1.set_title("Users per Step", fontsize=12, fontweight="bold", color="#1A1A2E")
    ax1.grid(axis="x", color=COLOR_GRID, linewidth=0.8)
    ax1.set_axisbelow(True)
    ax1.spines[["top","right","left"]].set_visible(False)

    # Annotate bar values
    for bar, u in zip(bars, users):
        ax1.text(bar.get_width() + max(users) * 0.01, bar.get_y() + bar.get_height() / 2,
                 f"{u:,}", va="center", fontsize=9, color="#374151")

    # ── Right: Drop-off % ──
    ax2 = axes[1]
    ax2.set_facecolor(COLOR_BG)

    drop_pcts  = df["drop_pct"].tolist()
    bar_colors = [COLOR_SEVERE if s == "severe" else
                  COLOR_HIGH   if s == "high"   else
                  COLOR_OK     for s in df["severity"]]

    bars2 = ax2.barh(range(len(labels)), drop_pcts, color=bar_colors,
                     height=0.6, edgecolor="white", linewidth=0.5)

    ax2.set_yticks(range(len(labels)))
    ax2.set_yticklabels([""] * len(labels))  # labels already on left
    ax2.invert_yaxis()
    ax2.set_xlabel("Drop-off %", fontsize=10, color="#6B7280")
    ax2.set_title("Step-over-Step Drop-off %", fontsize=12,
                  fontweight="bold", color="#1A1A2E")
    ax2.axvline(HIGH_DROP_THRESHOLD,   color=COLOR_HIGH,   linestyle="--",
                linewidth=1, alpha=0.7, label=f"High ({HIGH_DROP_THRESHOLD}%)")
    ax2.axvline(SEVERE_DROP_THRESHOLD, color=COLOR_SEVERE, linestyle="--",
                linewidth=1, alpha=0.7, label=f"Severe ({SEVERE_DROP_THRESHOLD}%)")
    ax2.grid(axis="x", color=COLOR_GRID, linewidth=0.8)
    ax2.set_axisbelow(True)
    ax2.spines[["top","right","left"]].set_visible(False)

    for bar, p in zip(bars2, drop_pcts):
        if p > 0:
            ax2.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
                     f"{p}%", va="center", fontsize=9, color="#374151")

    # Legend
    legend_patches = [
        mpatches.Patch(color=COLOR_OK,     label="OK (< 25%)"),
        mpatches.Patch(color=COLOR_HIGH,   label=f"High friction (≥ {HIGH_DROP_THRESHOLD}%)"),
        mpatches.Patch(color=COLOR_SEVERE, label=f"Severe friction (≥ {SEVERE_DROP_THRESHOLD}%)"),
    ]
    fig.legend(handles=legend_patches, loc="lower center", ncol=3,
               fontsize=9, frameon=False, bbox_to_anchor=(0.5, -0.04))

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight", facecolor=COLOR_BG)
    plt.close()
    print(f"  Chart saved → {output_path}")


# ── AI Analysis ────────────────────────────────────────────────────────────────

def build_prompt(df: pd.DataFrame) -> str:
    """Construct the prompt for Claude."""
    lines = []
    for _, row in df.iterrows():
        line = (f"  Step: {row['step']} | Users: {row['users']:,} | "
                f"Drop-off: {row['drop_pct']}% ({row['severity'].upper()}) | "
                f"Overall conversion: {row['conv_from_top']}%")
        if row["description"]:
            line += f" | What happens: {row['description']}"
        lines.append(line)

    funnel_text = "\n".join(lines)

    return textwrap.dedent(f"""
        You are a senior product manager specializing in user onboarding and activation funnels.
        
        Below is step-by-step data from a patient/user onboarding funnel. Each row shows how many
        users reached that step, the percentage who dropped off before the next step, and a severity
        rating (OK / HIGH / SEVERE).

        FUNNEL DATA:
        {funnel_text}

        Your task: produce a structured analysis report with these exact sections:

        ## Executive Summary
        2-3 sentences summarizing overall funnel health, total conversion rate, and the biggest risk.

        ## Key Metrics
        - Total users entering the funnel
        - Users completing the funnel
        - Overall end-to-end conversion rate
        - Biggest single drop-off point (step name + % lost)
        - Number of HIGH and SEVERE friction steps

        ## Friction Point Analysis
        For each HIGH or SEVERE step, write a short block covering:
        - Step name and drop-off rate
        - Most likely causes of drop-off (be specific and realistic)
        - User psychology / what the user is feeling at this moment

        ## Recommended Fixes
        For each friction point identified above, give 2-3 concrete, actionable fixes ranked by
        expected impact. Be specific — name the actual intervention, not vague advice.
        Include a rough effort estimate (Low / Medium / High).

        ## Quick Wins
        List 3 things that could be shipped in under 2 weeks that would meaningfully improve conversion.

        ## Experimentation Roadmap
        Suggest 3 A/B tests, each with a clear hypothesis, what to test, and what metric to measure.

        Be direct, specific, and opinionated. Write like a PM presenting to a CPO, not a consultant
        hedging everything. Avoid generic advice — every recommendation should be grounded in the
        specific funnel data provided.
    """).strip()


def call_claude(prompt: str, api_key: str) -> str:
    """Call the Anthropic API and return the response text."""
    headers = {
        "x-api-key":         api_key,
        "anthropic-version": "2023-06-01",
        "content-type":      "application/json",
    }
    payload = {
        "model":      ANTHROPIC_MODEL,
        "max_tokens": 2000,
        "messages":   [{"role": "user", "content": prompt}],
    }

    print("  Calling Claude API for analysis...")
    try:
        resp = requests.post(ANTHROPIC_API_URL, headers=headers,
                             json=payload, timeout=60)
        resp.raise_for_status()
    except requests.exceptions.HTTPError as e:
        sys.exit(f"[ERROR] API request failed: {e}\nResponse: {resp.text}")
    except requests.exceptions.RequestException as e:
        sys.exit(f"[ERROR] Network error: {e}")

    data = resp.json()
    text_blocks = [b["text"] for b in data.get("content", []) if b.get("type") == "text"]
    if not text_blocks:
        sys.exit("[ERROR] No text in API response. Full response:\n" + json.dumps(data, indent=2))

    return "\n".join(text_blocks)


# ── Report Writing ─────────────────────────────────────────────────────────────

def write_report(df: pd.DataFrame, ai_analysis: str, chart_path: str,
                 output_path: str, source_file: str):
    """Write the final markdown report."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    header = textwrap.dedent(f"""
        # Funnel Drop-off Analysis Report
        Generated: {now}  
        Source: {source_file}  
        Chart: {chart_path}

        ---

        ## Raw Funnel Data

        | Step | Users | Drop-off % | Drop-off Users | Overall Conv. | Severity |
        |------|------:|-----------:|---------------:|--------------:|----------|
    """).lstrip()

    rows = []
    for _, r in df.iterrows():
        sev_icon = "🔴" if r["severity"] == "severe" else "🟡" if r["severity"] == "high" else "🟢"
        rows.append(
            f"| {r['step']} | {r['users']:,} | {r['drop_pct']}% | "
            f"{r['drop_users']:,} | {r['conv_from_top']}% | {sev_icon} {r['severity'].upper()} |"
        )

    report = header + "\n".join(rows) + "\n\n---\n\n" + ai_analysis + "\n"

    Path(output_path).write_text(report, encoding="utf-8")
    print(f"  Report saved → {output_path}")


# ── CLI ────────────────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="Analyze patient/user onboarding funnel drop-off and generate AI-powered recommendations.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
            Example:
              python analyze_funnel.py --file sample_funnel.csv --api-key sk-ant-...

            CSV must have columns: step, users
            Optional column:       description
        """)
    )
    parser.add_argument("--file",    required=True,  help="Path to funnel CSV file")
    parser.add_argument("--api-key", required=False, help="Anthropic API key (or set ANTHROPIC_API_KEY env var)")
    parser.add_argument("--out-dir", default=".",    help="Directory to save outputs (default: current dir)")
    return parser.parse_args()


def main():
    args = parse_args()

    api_key = args.api_key or os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        sys.exit("[ERROR] Provide your Anthropic API key via --api-key or ANTHROPIC_API_KEY env var.")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stem        = Path(args.file).stem
    chart_path  = str(out_dir / f"{stem}_chart.png")
    report_path = str(out_dir / f"{stem}_report.md")

    print("\n🔍 Funnel Drop-off Analyzer")
    print("=" * 40)

    print("\n[1/4] Loading CSV...")
    df = load_csv(args.file)
    print(f"  Loaded {len(df)} funnel steps, {df['users'].iloc[0]:,} users at top")

    print("\n[2/4] Computing metrics...")
    df = compute_metrics(df)
    severe = (df["severity"] == "severe").sum()
    high   = (df["severity"] == "high").sum()
    print(f"  Found {severe} SEVERE and {high} HIGH friction steps")

    print("\n[3/4] Generating chart...")
    generate_chart(df, chart_path)

    print("\n[4/4] Running AI analysis...")
    prompt      = build_prompt(df)
    ai_analysis = call_claude(prompt, api_key)
    write_report(df, ai_analysis, chart_path, report_path, args.file)

    # Print summary to terminal
    top   = df["users"].iloc[0]
    bot   = df["users"].iloc[-1]
    worst = df.loc[df["drop_pct"].idxmax()]

    print("\n" + "=" * 40)
    print("✅ Analysis complete!")
    print(f"   Overall conversion:  {bot:,} / {top:,} = {bot/top*100:.1f}%")
    print(f"   Biggest drop-off:    {worst['step']} ({worst['drop_pct']}%)")
    print(f"   Chart  → {chart_path}")
    print(f"   Report → {report_path}")
    print("=" * 40 + "\n")


if __name__ == "__main__":
    main()
