# AI Support Ticket Management Assistant

A production-minded, full-stack **AI Support Ticket Management Assistant** built with **Python**, **Streamlit**, **Google Gemini API (`google-genai`)**, and **Neon PostgreSQL**.

Customers can describe their issues to an AI assistant that collects and validates required details, confirms before submission, and creates real support tickets in PostgreSQL. Customers can also track their tickets by Ticket ID. Administrators can authenticate with a secure PIN to view live metrics, search and filter tickets, inspect activity history, and update ticket statuses.

---

## Features

- **Customer Support Chat (AI-Powered):**
  - Conversational intake using Google Gemini (`gemini-3.5-flash-lite`) with function/tool calling.
  - Collects customer name, email, subject, complaint description, and category (`Network`, `Hardware`, `Software`, `Account`, `Billing`, `General Support`).
  - Summarizes details and requires explicit customer confirmation before creating a ticket.
  - Prevents duplicate ticket creation and handles API/database errors gracefully.

- **Ticket Tracking:**
  - Customers can track their ticket status and status history using their unique Ticket ID (e.g., `TKT-1A2B3C4D`).
  - Limits exposed fields to non-sensitive status details.

- **Admin Dashboard:**
  - PIN-based authentication (`ADMIN_PIN`) with fail-closed behavior and per-operation authorization checks.
  - Live metrics: Total, Open, In Progress, Pending, Resolved, and Closed tickets.
  - Search by Ticket ID, customer name, or email; filter by status and category.
  - Read-only original complaint description (no editing or deletion allowed).
  - Status updates with confirmation, `updated_at` timestamp updates, and automatic `ticket_activity` logging.

---

## Technology Stack

- **Frontend:** Streamlit
- **AI / LLM:** Google Gemini API (`google-genai`)
- **Database:** Neon PostgreSQL (`psycopg2-binary`)
- **Data Processing:** Pandas
- **Configuration:** `python-dotenv`

---

## Project Structure

```text
AI-Ticket-Management/
├── app.py               # Main Streamlit entry point & navigation
├── ai_assistant.py      # Gemini AI chat & function calling tools
├── ticket_service.py    # Backend ticket CRUD, validation & metrics
├── admin.py             # Admin authentication & dashboard UI
├── database.py          # PostgreSQL connection & schema initialization
├── test_app.py          # Automated test suite
├── requirements.txt     # Python dependencies
├── .gitignore           # Excludes sensitive and unnecessary files
└── README.md            # Project documentation
```

---

## Live Application

**Live Website:** [Open AI Support Ticket Management Assistant](https://your-streamlit-app-url)

**GitHub Repository:** [AI_TICKET_MANAGEMENT](https://github.com/Barath3004/AI_TICKET_MANAGEMENT)

### Admin Demo Access

- Admin Dashboard: Available inside the live application.
- Current Demo PIN: `1234`

**Note:** This is a temporary evaluation PIN. Anyone who can access this public README can see it. Change the PIN after evaluation and never reuse it for a private or production system.

---

## Local Setup Instructions

1. **Clone the repository:**

   ```bash
   git clone https://github.com/Barath3004/AI_TICKET_MANAGEMENT.git
   cd AI-Ticket-Management
   ```

2. **Create and activate a virtual environment:**

   ```bash
   python -m venv venv
   ```

   Windows PowerShell:

   ```powershell
   venv\Scripts\Activate.ps1
   ```

   Windows Command Prompt:

   ```cmd
   venv\Scripts\activate.bat
   ```

   macOS/Linux:

   ```bash
   source venv/bin/activate
   ```

3. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**

   Create a `.env` file in the project root:

   ```env
   GEMINI_API_KEY=your_gemini_api_key
   DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
   ADMIN_PIN=your_secure_admin_pin
   ```

5. **Initialize the database tables (if not already created):**

   ```bash
   python database.py
   ```

---

## Service Setup Guides

### Neon PostgreSQL Setup

1. Create a free project at [Neon](https://neon.tech/).
2. Copy the PostgreSQL connection string (with `?sslmode=require`).
3. Paste it into `DATABASE_URL` in your `.env` file.

### Gemini API Setup

1. Obtain an API key from [Google AI Studio](https://aistudio.google.com/).
2. Paste it into `GEMINI_API_KEY` in your `.env` file.

### Admin PIN Setup

- Set `ADMIN_PIN` in `.env` (or Streamlit Secrets) to a strong PIN.
- Never hardcode the PIN in source code.
- If `ADMIN_PIN` is missing, admin access is automatically disabled.

---

## Running the Application

```bash
streamlit run app.py
```

Open the local URL shown in the terminal (typically `http://localhost:8501`).

---

## Running Tests

Run the automated test suite:

```bash
python -m unittest test_app.py -v
```

Tests verify PostgreSQL connectivity, ticket creation, unique ID generation, input/email validation, status updates, activity history, description preservation, admin authorization, and Gemini tool/error handling. Test records are automatically cleaned up after the suite completes.

---

## Deployment on Streamlit Community Cloud

1. Push your code to a GitHub repository (ensure `.env` and `venv/` are excluded via `.gitignore`).
2. Go to [Streamlit Community Cloud](https://share.streamlit.io/) and click **New app**.
3. Select your repository, branch, and set the main file path to `app.py`.
4. Open **Advanced settings → Secrets** and add:

   ```toml
   GEMINI_API_KEY = "your_gemini_api_key"
   DATABASE_URL = "your_neon_postgresql_connection_string"
   ADMIN_PIN = "your_secure_admin_pin"
   ```

5. Click **Deploy**.

**Important:** Never commit `.env` or Streamlit secrets to GitHub. Keep API keys and database credentials private.