# Self-Optimizing Query Tuner

A self-optimizing MySQL query tuner featuring a modern, responsive React dashboard with customizable themes, accent color pickers, automated index recommendations, cost-benefit tradeoff evaluations, query rewrites, unused/redundant index cleanup, and exportable printable reports.

---

## 🌟 Key Features

### 1. **Automated Tuning Pipeline**
- **Capture**: Monitors and logs slow queries exceeding configured thresholds (`slow_ms`).
- **Analyze**: Automatically inspects execution plans (`EXPLAIN FORMAT=JSON`) to detect Full Table Scans (`ALL`), rows examined, and access types.
- **Recommend**: Intelligently proposes composite indexes based on equality columns (ordered by distinct cardinality) and range filters, preventing duplicate or redundant suggestions.
- **Test (Safe Evaluation)**: Tests candidate indexes invisibly (`CREATE INDEX ... INVISIBLE`), compares before/after execution latency (`PERFORMANCE_COUNTER`), and measures the trade-off costs.
- **Decide (Auto or Approval Mode)**: Automatically keeps indexes that meet rigorous thresholds or holds them for manual operator approval. Automatically rolls back indexes that fail to meet performance criteria or introduce excessive insert overhead.

### 2. **Cost-Benefit Trade-Off Analysis**
- **Disk Size Tracking**: Calculates exact index disk size footprint via `information_schema` and `innodb_index_stats`.
- **Insert Overhead Measurement**: Dynamically measures write regression percentage (`insert_overhead_pct`) and extra latency per 10,000 inserts (`extra_ms_per_10k`) on scratch test tables.
- **Safety Guards**: Configurable criteria for minimum percentage improvement, minimum time saved (ms), and maximum allowable insert overhead.

### 3. **Query Rewrites & Index Cleanup**
- **Query Rewrite Suggestions**: Identifies anti-patterns or sub-optimal SQL constructs that cannot be resolved via indexes alone and provides actionable advice with example rewrites.
- **Index Cleanup**: Scans for redundant indexes (prefix overlap) and unused indexes (zero table I/O waits via `performance_schema`), providing one-click safe drop commands.

### 4. **Modern, Polished React Dashboard**
- **Typography & Aesthetics**: Styled using elegant typefaces (*Fraunces*, *Inter*, and *JetBrains Mono*).
- **Theme Modes**: Light, Dark, and System modes with instant persistence (`localStorage` + `data-theme`).
- **Accent Color Picker**: Customizable accent swatches (Teal, Blue, Purple, Orange, Coral) persisting across sessions with dynamic contrast calculations.
- **Interactive Visualizations**: Visual before/after latency comparison charts with animated transitions.
- **Export Capabilities**: CSV data download and clean printable/PDF report views (`/api/export/report`).

---

## 🏗️ Architecture & Tech Stack

### Backend (`Python / Flask / MySQL`)
- **`api.py`**: REST JSON API backing the dashboard, handling job orchestration (`capture.py`, `tune.py`, `cycle`, etc.), settings updates, CSV/HTML report exports, and safe MySQL index drop operations.
- **`common.py`**: Centralized database connection management (`mysql.connector`), DDL schema initialization, metrics measurement, index size calculations, and write-overhead benchmarking.
- **`capture.py` & `workload.py`**: Simulates and captures database workloads.
- **`analyze.py`**: Runs and parses `EXPLAIN` execution plans.
- **`recommend.py`**: Generates intelligent index suggestions.
- **`tune.py`**: Executes invisible index testing and cost/benefit verification.
- **`cleanup_check.py`**: Discovers unused and redundant indexes.
- **`snapshot.py` & `reset.py`**: Manages performance snapshots and demo resets.

### Frontend (`React 18 / Vite 5 / CSS Variables`)
- **`App.jsx`**: Main application container managing routing (`#overview`, `#slow`, `#recs`, `#rewrites`, `#cleanup`, `#history`, `#indexes`, `#settings`), real-time polling (every 5 seconds), and appearance state (`localStorage`).
- **`components/`**: Modular views for Overview, Slow Queries, Recommendations, Rewrites, Index Cleanup, History, Live Indexes, Settings, Sidebar, and interactive Charts.

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.8+
- Node.js 18+ & npm
- MySQL Server running locally (default credentials: root / root)

### 1. Database Setup
Ensure your MySQL server is running and configured with `shop_db` (target database) and `tuner_db` (tuner memory). Update credentials in `common.py` if necessary.

### 2. Run the Backend API
```bash
python api.py
```
*(The API runs locally on port `5001` with debug enabled).*

### 3. Run the Frontend Dashboard
```bash
cd dashboard/dashboard
npm install
npm run dev
```
*(Open the provided local URL in your browser, e.g., `http://localhost:5173`).*

---

## ⚙️ Configuration Settings
You can configure tuning thresholds directly from the dashboard's **Settings** view or via the API:
- **`slow_ms`**: Threshold for slow queries (default: `50.0` ms).
- **`min_improvement_pct`**: Minimum execution speedup required to keep an index (default: `30.0`%).
- **`min_gain_ms`**: Minimum millisecond savings required (default: `5.0` ms).
- **`max_insert_overhead_pct`**: Maximum allowable insert performance degradation (default: `60.0`%).
- **`mode`**: Operating mode (`auto` for fully automated tuning, or `approval` for human-in-the-loop validation).

---

## 📜 License
MIT License
