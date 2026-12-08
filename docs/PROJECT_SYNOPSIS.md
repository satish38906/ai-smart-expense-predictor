# Project Synopsis

**Title:** AI Smart Expense Predictor - Intelligent Personal Finance Management and Expense Forecasting System
**Programme:** MCA, 1st Semester
**Submitted by:** _(your name, enrolment number, guide name)_

## 1. Abstract

Managing personal money is difficult because most people record expenses inconsistently and
only discover overspending after the month is over. This project presents *AI Smart Expense
Predictor*, a web-based personal finance system that combines everyday expense tracking with
machine learning. Users register securely, record income and expenses, define monthly budgets
and view dashboards of their finances. On top of this the system provides four intelligent
services: (1) automatic categorisation of expenses from their descriptions using TF-IDF
character n-grams and Logistic Regression, which learns from the user's own corrections;
(2) monthly expense forecasting, where Moving Average, Linear Regression and Random Forest
models are evaluated on the user's own history with a walk-forward backtest and the most
accurate one is used to predict upcoming spending; (3) spending-pattern analysis that
identifies high-spending categories, unusual expenses (robust median/MAD and IQR outlier
detection) and weekly and monthly habits; and (4) personalised saving recommendations that
compute a savings target from income and the user's goal and suggest where to cut spending.
The system is built with React (Vite), a Flask REST API secured with JWT, a Scikit-learn /
Pandas ML module and a PostgreSQL database, and is deployable on Vercel, Render and Neon.

**Keywords:** personal finance, expense prediction, time-series forecasting, text classification,
anomaly detection, Flask, React, PostgreSQL.

## 2. Introduction and Problem Statement

Existing expense apps mostly act as digital notebooks: they store transactions but leave the
analysis to the user. Manual categorisation is tedious, so records become incomplete, and there
is little forward-looking guidance. The problem addressed is: *how can a system reduce the
effort of recording expenses, forecast future spending from real history and give actionable,
personalised advice to improve savings?*

## 3. Objectives

1. Provide secure multi-user expense, income, category and budget management.
2. Automatically categorise expenses and allow manual correction that improves later predictions.
3. Forecast next month's total expense from the user's historical data and measure the forecast error.
4. Analyse spending patterns and detect unusual expenses.
5. Generate personalised saving suggestions and monthly saving targets.
6. Present everything through a responsive, easy-to-use dashboard and reports.
7. Build the system with a clean separation of frontend, backend, ML model and database, ready for cloud deployment.

## 4. Scope

**In scope:** single-currency-per-user tracking (INR, USD, EUR, GBP), manual entry of transactions,
monthly granularity forecasting, CSV export.
**Out of scope:** automatic bank or UPI import, multi-user/family accounts, mobile native apps,
investment tracking.

## 5. Proposed System

The user interacts with a React single-page application. The application calls a Flask REST API
over HTTPS with a JWT in the `Authorization` header. The API validates input, enforces that each
user can reach only their own rows, reads and writes PostgreSQL, and calls the `ai_model`
package for predictions. See `ARCHITECTURE.md` for diagrams, schema and API design.

## 6. Methodology (AI components)

| Feature | Technique | Input -> Output |
|---------|-----------|-----------------|
| Smart categorisation | TF-IDF (character 2-4 grams) + Logistic Regression; bootstrap corpus plus the user's confirmed labels (weighted x3) | description -> category + confidence |
| Expense forecasting | Moving average, Linear Regression (month index), Random Forest (lag-1, lag-2, index); model chosen by lowest walk-forward MAE | monthly totals -> next-month amount, confidence, MAE |
| Pattern analysis | Group-by aggregation with Pandas; modified z-score (median/MAD) per category; IQR fence fallback | expenses -> shares, trends, anomalies |
| Recommendations | Rule-based expert system over computed features (savings rate vs goal, category share thresholds, budget overrun, month-over-month spikes, recurring charges, forecast vs income) | income, expenses, budgets -> ranked suggestions |

Honest note: the recommender is deliberately rule-based (explainable) and fed by the ML outputs;
the categoriser and forecaster are trained models. Forecast accuracy depends on how much real
history the user has.

## 7. Hardware and Software Requirements

- Developer machine: 4 GB RAM, any modern OS, browser (Chrome/Edge/Firefox)
- Software: Python 3.11+, Node.js 18+, PostgreSQL 14+ (or Neon), Git
- Cloud (deployment): Vercel, Render, Neon (all have free tiers)

## 8. Expected Outcomes

A working, deployed web application with all ten modules, an ML module with unit tests, a
normalised PostgreSQL database, complete documentation and a test suite covering the API.

## 9. Testing

Automated tests (pytest): ML module (categorisation, forecasting, anomaly detection,
recommendations) and API (authentication, validation, data isolation between users, CRUD, AI endpoints).
Manual testing: user flows in the browser on desktop and mobile widths.

## 10. Future Enhancements

Bank statement/UPI import, per-category forecasts, receipt OCR, recurring-transaction
automation, email alerts for budget overruns, mobile app, deep-learning forecasters when more data is available.

## 11. References

- Scikit-learn documentation - https://scikit-learn.org
- Pandas documentation - https://pandas.pydata.org
- Flask documentation - https://flask.palletsprojects.com
- React documentation - https://react.dev
- PostgreSQL documentation - https://www.postgresql.org/docs
- RFC 7519, JSON Web Token (JWT)
- R. J. Hyndman and G. Athanasopoulos, *Forecasting: Principles and Practice*
