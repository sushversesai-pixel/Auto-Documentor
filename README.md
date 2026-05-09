# 🚀 Auto Documenter

**Auto Documenter** is a professional developer productivity platform that automatically generates, updates, and deploys high-quality project documentation using AI.

Built as a production-quality full-stack tool, it reduces manual effort by scanning source code, extracting technical metadata, and transforming it into a searchable, mobile-responsive documentation website.

---

## ✨ Features

- **🔍 Multi-Language Repository Scanner**
  - Supports Python, JavaScript, TypeScript, Java, and C++.
  - Automatically filters `node_modules`, `build`, and `.git`.
- **🤖 AI-Powered Generation (Gemini 1.5)**
  - **Smart README:** Professional overview with tech stack, features, and structure.
  - **API Documentation:** Detailed tables of classes, methods, and functions.
  - **Architecture Diagrams:** Mermaid.js dependency flowcharts.
- **🌐 Documentation Hub**
  - Built with **MkDocs Material Theme**.
  - Dynamic navigation, full-text search, and dark/light mode.
- **📊 Developer Dashboard**
  - Clean, modern UI with **Vanilla CSS** and Glassmorphism.
  - Project Analytics: Coverage percentage, language stats, and scan history.
- **🔄 CI/CD Automation**
  - Integrated GitHub Actions for automated deployment to GitHub Pages on every push.

---

## 🛠️ Tech Stack

- **Frontend:** Next.js 14, React, Vanilla CSS (Custom Design System).
- **Backend:** FastAPI (Python), SQLAlchemy, SQLite.
- **AI Engine:** Google Gemini AI (Generative AI).
- **Static Site:** MkDocs (Material Theme).
- **Deployment:** Docker, GitHub Actions.

---

## 🚀 Quick Start

### 1. Prerequisites
- Docker & Docker Compose
- Google Gemini API Key ([Get it here](https://aistudio.google.com/app/apikey))

### 2. Installation
Clone the repository:
```bash
git clone https://github.com/your-username/auto-documenter.git
cd auto-documenter
```

Set up your environment variables:
Create a `.env` file in the root:
```env
GOOGLE_API_KEY=your_gemini_api_key
```

### 3. Run with Docker
Start the full-stack application:
```bash
docker-compose up --build
```

Access the platform:
- **Dashboard:** [http://localhost:3000](http://localhost:3000)
- **API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 📂 Project Structure

```text
├── frontend/         # Next.js Dashboard
├── backend/          # FastAPI & AI Engine
│   ├── core/         # Scanner, Extractor, Generator, Builder
│   ├── api/          # REST Routes
│   └── models/       # Database Schema
├── workflows/        # CI/CD GitHub Action Templates
├── generated-docs/   # Build output folder
└── templates/        # MkDocs & Markdown Templates
```

---

## 🛡️ Security & Best Practices
- **Environment Variables:** All secrets managed via `.env`.
- **Modularity:** Clean separation of concerns between scanner, extractor, and generator.
- **Validation:** Pydantic models for request validation and error handling.

---

## 🤝 Contributing
Contributions are welcome! Please see the [Contribution Guidelines](CONTRIBUTING.md) for more details.

## 📄 License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
