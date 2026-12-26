# Bank credit risk in Tableau

**Which loan portfolios deserve a closer look when the overall loss rate looks low?**

In 2026 Q3, U.S. commercial banks outside the largest 100 had a lower annualized net charge-off rate overall (0.34% vs. 0.59%). For credit cards, those same banks had more than twice the rate of the largest 100 (7.56% vs. 3.54%).

![Tableau comparison of nine loan portfolios with credit card delinquency and net charge-off trends for both bank groups.](previews/portfolio-comparison.png)

[Compare the gaps in basis points](comparison.svg)

## What I would flag in a quarterly review

I would separate high loss rates from rising ones. That distinction changes which questions I would ask the credit team.

- **Credit cards had the highest loss rates in both groups.** At other banks the rate fell from 8.82% to 7.56% in a year. The largest 100 saw a decline from 4.06% to 3.54%. I would ask how much each group has outstanding on cards before drawing conclusions about the dollar impact.
- **Commercial and industrial loans were moving in opposite directions.** At other banks, delinquency rose from 1.75% to 1.98% and net charge-offs rose from 0.52% to 0.61%. At the largest 100, the rates fell by 10 and 4 basis points respectively. I would look for a breakdown by industry or loan vintage to see where the increases were concentrated.

## Explore the dashboards

Download [Credit risk.twbx](Credit%20risk.twbx) and open it locally in Tableau. The packaged workbook includes the data. For a browser view, download [dashboard.html](dashboard.html) and open the saved file. This companion includes a table of the individual quarter pairs.

1. **Portfolio comparison** keeps the 2026 Q3 rates by loan type in view. Change the portfolio from credit cards to commercial and industrial loans to see how the two trends differ. RE means real estate and C&I means commercial and industrial.
2. **Timing** compares changes in delinquency with later changes in net charge-offs. Select credit cards and change the horizon from one to four quarters. The counts below the scatterplots show how many quarters qualify, how often delinquency rose and how often both rates rose.

## How often did higher delinquency precede higher loss rates?

For each bank group and portfolio, I compare delinquency with the same quarter a year earlier. For a horizon of one quarter, I then compare the **next** quarter’s net charge-off rate with its own year-earlier value. This keeps the seasonal comparison consistent. Each difference is in basis points (100 bp = 1 percentage point).

![One quarter ahead, card loss rates rose after delinquency rose in 24 of 25 quarters for the largest banks and 19 of 23 for other banks.](previews/timing.png)

| Credit cards | Horizon | Loss rate rose across all eligible pairs | Loss rate rose after delinquency rose |
|---|---:|---:|---:|
| 100 largest | 1 quarter | 26 of 42 (62%) | 24 of 25 (96%) |
| Other banks | 1 quarter | 21 of 42 (50%) | 19 of 23 (83%) |
| 100 largest | 4 quarters | 23 of 39 (59%) | 18 of 25 (72%) |
| Other banks | 4 quarters | 19 of 39 (49%) | 12 of 23 (52%) |

At other banks the gap between the two frequencies shrank from about 33 percentage points at one quarter to 3 points at four quarters. I would use delinquency as a prompt to review the next quarter’s card figures. It would take a separate, out-of-sample test with data available at each decision date to evaluate a forecast.

The first four quarters lack a year-earlier comparison. The last one to four lack follow-up, depending on the horizon. This leaves 43 minus the horizon in eligible pairs. A tie in either change counts as flat for direction. A rise requires a strictly positive change. Annual comparisons overlap, adjacent quarters can move together and published values can be revised. These frequencies describe bank groups over time and cannot identify causes or track individual borrowers.

## Data and definitions

The [Federal Reserve Board release](https://www.federalreserve.gov/releases/chargeoff/) dated December 1, 2026 supplies four seasonally adjusted tables. The [calculation notes](https://www.federalreserve.gov/releases/chargeoff/about.htm) explain the underlying Call Report measures.

| Bank group | Delinquency | Net charge-offs |
|---|---|---|
| 100 largest by consolidated assets | [deltop100sa.htm](https://www.federalreserve.gov/releases/chargeoff/deltop100sa.htm) | [chgtop100sa.htm](https://www.federalreserve.gov/releases/chargeoff/chgtop100sa.htm) |
| All remaining commercial banks | [delothersa.htm](https://www.federalreserve.gov/releases/chargeoff/delothersa.htm) | [chgothersa.htm](https://www.federalreserve.gov/releases/chargeoff/chgothersa.htm) |

- [rates.csv](data/rates.csv) contains 47 quarters from 2015 Q1 through 2026 Q3 × two groups × nine portfolio views = 846 observations. Each contains two rates in whole basis points. Quarter-start dates label the reporting period.
- Delinquency measures the share of outstanding balances that are 30 or more days past due and still accruing interest, plus nonaccrual loans. Net charge-offs deduct recoveries and are expressed at an annual rate relative to average balances. Recoveries can exceed write-offs.
- The all-loan rate comes directly from the Board. The eight selected categories have different denominators and do not sum to the total. Real estate subcategories cover domestic offices. Bank membership and loan mix can change over time.
- [trends.csv](data/trends.csv) stores fractional rates, annual changes and four forward changes in basis points. [timing.csv](data/timing.csv) summarizes the matched pairs. Tableau parameters select a portfolio and horizon, calculated fields identify complete pairs and conditional counts, and the extract preserves missing values.

The Board’s [reuse policy](https://www.federalreserve.gov/disclaimer.htm) places its information in the public domain unless otherwise marked. The data here are credited aggregate rates. No separate license is granted for the project code or workbook.

## Reproduce the analysis

Use 64-bit Python 3.12 on Windows. Run these commands in the project directory. The build uses the included snapshot and replaces the generated outputs. Save any manual workbook edits separately.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
.\.venv\Scripts\python.exe -m unittest -v
```

The build runs the Tableau Hyper API locally. The tests check coverage, headline figures, calendar joins, direction counts, the browser data and the packaged workbook including every extract row. Hyper file metadata can vary between builds. To check the browser logic for all 36 parameter combinations, run `node check_preview.cjs` with Node.js 24. No npm packages are needed.

To re-extract rates, save the four linked HTML tables with the filenames shown above in a separate folder. In a working copy, run `.\.venv\Scripts\python.exe prepare.py path\to\tables` before building. The parser selects the fixed 2015 Q1–2026 Q3 window and checks table headers and coverage. Later releases may revise these figures. Compare the snapshot before replacing it and revisit the findings if any values changed.

## My role

I chose banking credit risk because I wanted to spend more time working with financial data in Tableau. I guided the project through prompts, with AI assistance for data preparation, dashboard design, implementation, testing and documentation.
