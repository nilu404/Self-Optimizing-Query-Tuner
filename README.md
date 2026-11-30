# Self-Optimizing Query Tuner

A self-optimizing MySQL query tuner featuring a responsive React dashboard with themes, accent customization, and automated index recommendations.

## Features
- **Modern UI & Typography**: Styled with Fraunces, Inter, and JetBrains Mono.
- **Theme Modes**: Light, Dark, and System modes with instant persistence (`localStorage` + `data-theme`).
- **Accent Color Picker**: Customizable accent swatches (Teal, Blue, Purple, Orange, Coral) persisting across sessions.
- **Performance Analytics**: Visual before/after charts, slow query analysis, query rewrites, and index cleanup recommendations.
- **Printable Reports**: Exportable data and clean printable/PDF report views.

## Tech Stack
- **Frontend**: React 18, Vite 5, CSS Custom Properties (Variables)
- **Backend**: Python (FastAPI / Flask) & MySQL

## Quick Start

### 1. Backend API
```bash
python api.py
```

### 2. Frontend Dashboard
```bash
cd dashboard/dashboard
npm install
npm run dev
```

## License
MIT
