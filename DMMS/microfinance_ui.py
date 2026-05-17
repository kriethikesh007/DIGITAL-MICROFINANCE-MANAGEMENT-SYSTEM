import os
import sys
from datetime import datetime
from pathlib import Path


def configure_tk_paths():
    python_dir = Path(sys.base_prefix)
    tcl_dir = python_dir / "tcl" / "tcl8.6"
    tk_dir = python_dir / "tcl" / "tk8.6"

    if "TCL_LIBRARY" not in os.environ and tcl_dir.exists():
        os.environ["TCL_LIBRARY"] = str(tcl_dir)

    if "TK_LIBRARY" not in os.environ and tk_dir.exists():
        os.environ["TK_LIBRARY"] = str(tk_dir)


configure_tk_paths()

import tkinter as tk
from tkinter import messagebox, ttk

from pymongo.errors import PyMongoError

from analytics import build_insights, calculate_portfolio_metrics, show_portfolio_charts
from auth import login, register_user
from database import DATABASE_MODE, DATABASE_NOTE, borrowers, get_database_status, loans, repayments
from models import LoanApplication

# ── Colour palette ────────────────────────────────────────────────────────────
BG          = "#f5efe6"
SURFACE     = "#fffaf4"
PRIMARY     = "#0f766e"
PRIMARY_DARK= "#115e59"
ACCENT      = "#c27c2c"
TEXT        = "#16324f"
MUTED       = "#5b6b7a"
DANGER      = "#c2410c"


def format_currency(amount):
    return f"Rs. {amount:,.0f}"


def backend_text_from_mode():
    if DATABASE_MODE == "mongo":
        return "Connected to local MongoDB."
    return "Local MongoDB is unavailable."


# ── Shared widget helpers ─────────────────────────────────────────────────────

def make_action_button(parent, text, command, bg_color, row, column, padx=6):
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg_color,
        fg="white",
        activebackground=PRIMARY_DARK,
        activeforeground="white",
        bd=0,
        padx=16,
        pady=10,
        font=("Segoe UI Semibold", 10),
        cursor="hand2",
    )
    btn.grid(row=row, column=column, padx=padx)
    return btn


def create_card(parent):
    return tk.Frame(parent, bg=SURFACE, bd=0, highlightthickness=1, highlightbackground="#e5d7c5")


def apply_common_styles():
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TNotebook", background=BG, borderwidth=0)
    style.configure("TNotebook.Tab", padding=(18, 10), background="#ece3d6", foreground=TEXT)
    style.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", PRIMARY_DARK)])
    style.configure("Header.TLabel",    background=BG,     foreground=TEXT,        font=("Segoe UI Semibold", 22))
    style.configure("SubHeader.TLabel", background=BG,     foreground=MUTED,       font=("Segoe UI", 10))
    style.configure("CardTitle.TLabel", background=SURFACE, foreground=MUTED,      font=("Segoe UI", 10))
    style.configure("CardValue.TLabel", background=SURFACE, foreground=TEXT,        font=("Segoe UI Semibold", 18))
    style.configure("Body.TLabel",      background=SURFACE, foreground=TEXT,        font=("Segoe UI", 10))
    style.configure("Treeview", rowheight=28, font=("Segoe UI", 10),
                    fieldbackground=SURFACE, background=SURFACE)
    style.configure("Treeview.Heading", font=("Segoe UI Semibold", 10),
                    background="#e7dccd", foreground=TEXT)
    style.map("Treeview", background=[("selected", "#d9ece9")], foreground=[("selected", TEXT)])


# ── Root controller ───────────────────────────────────────────────────────────

class MainApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Digital Microfinance Management System")
        self.geometry("1280x780")
        self.minsize(1160, 720)
        self.configure(bg=BG)

        apply_common_styles()

        self.current_user = None
        self.container = tk.Frame(self)
        self.container.pack(side="top", fill="both", expand=True)
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self._active_frame = None
        self.show_login()

    def _swap(self, frame):
        if self._active_frame is not None:
            self._active_frame.destroy()
        
        self._active_frame = frame
        frame.grid(row=0, column=0, sticky="nsew")
        
        # Ensure the container weights are correct
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)
        
        # Force the UI to refresh layout
        self.update_idletasks()
        frame.update()
        
        try:
            frame.focus_set()
        except Exception:
            pass
        
        # Bring to front and force full redraw
        frame.tkraise()
        self.update()

    def show_login(self):
        self.current_user = None
        self._swap(LoginScreen(parent=self.container, controller=self))

    def login_success(self, user_data):
        self.current_user = user_data
        if user_data.get("role") == "admin":
            self._swap(AdminScreen(parent=self.container, controller=self))
        else:
            self._swap(UserScreen(parent=self.container, controller=self))

    def logout(self):
        # Slightly longer delay to ensure all event processing is complete
        # before swapping to the login screen.
        self.after(50, self.show_login)


# ── Login / Registration screen ───────────────────────────────────────────────

class LoginScreen(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG)
        self.controller = controller
        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        # Configure grid for proper frame sizing
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self._build_ui()

    def _build_ui(self):
        # Center the card using grid weights (configured in __init__)
        card = tk.Frame(self, bg=SURFACE, bd=0, highlightthickness=1, highlightbackground="#e5d7c5")
        card.grid(row=0, column=0)
        
        # Fix the card size
        card.grid_propagate(False)
        card.configure(width=420, height=540)

        # Header bar
        header = tk.Frame(card, bg=PRIMARY, height=80)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header,
            text="DMMS  ·  Login",
            bg=PRIMARY, fg="white",
            font=("Segoe UI Semibold", 18),
        ).pack(expand=True)

        body = tk.Frame(card, bg=SURFACE, padx=40, pady=30)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Welcome Back", bg=SURFACE, fg=TEXT,
                 font=("Segoe UI Semibold", 16)).pack(pady=(0, 4))
        tk.Label(body, text="Sign in with your credentials below.",
                 bg=SURFACE, fg=MUTED, font=("Segoe UI", 10)).pack(pady=(0, 20))

        self._field(body, "Username", self.username_var, show=None)
        self._field(body, "Password", self.password_var, show="•")

        # Bind Enter key to this frame only (avoid global bindings persisting)
        self.bind("<Return>", lambda _e: self._handle_login())

        tk.Button(
            body, text="Sign In", command=self._handle_login,
            bg=PRIMARY, fg="white",
            font=("Segoe UI Semibold", 11), bd=0, cursor="hand2",
            activebackground=PRIMARY_DARK, activeforeground="white",
        ).pack(fill="x", pady=(8, 4), ipady=10)

        tk.Frame(body, bg="#e5d7c5", height=1).pack(fill="x", pady=10)

        tk.Label(body, text="New user?", bg=SURFACE, fg=MUTED,
                 font=("Segoe UI", 10)).pack()
        tk.Button(
            body, text="Register New Account", command=self._handle_register,
            bg=SURFACE, fg=PRIMARY,
            font=("Segoe UI Semibold", 10), bd=0, cursor="hand2",
            activebackground=SURFACE,
        ).pack(fill="x", pady=4)

    def _field(self, parent, label, var, show):
        tk.Label(parent, text=label, bg=SURFACE, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w")
        tk.Entry(parent, textvariable=var,
                 font=("Segoe UI", 11), bd=1, relief="solid",
                 **({"show": show} if show else {})).pack(
            fill="x", pady=(5, 14), ipady=8)

    def _handle_login(self):
        user = login(self.username_var.get(), self.password_var.get())
        if user:
            # Remove the frame-level binding when navigating away
            try:
                self.unbind("<Return>")
            except Exception:
                pass
            self.controller.login_success(user)
        else:
            messagebox.showerror("Login Failed", "Invalid username or password.")

    def _handle_register(self):
        username = self.username_var.get().strip()
        password = self.password_var.get().strip()
        if not username or not password:
            messagebox.showwarning("Registration", "Please enter both username and password.")
            return
        if register_user(username, password):
            messagebox.showinfo("Registered", f"Account '{username}' created. You may now sign in.")
        else:
            messagebox.showerror("Registration Failed", "That username is already taken.")


# ── Admin screen ──────────────────────────────────────────────────────────────

class AdminScreen(tk.Frame):
    """Full management view — Dashboard, Portfolio, and Repayments tabs."""

    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG)
        self.controller = controller

        # Data caches
        self.loan_cache       = []
        self.repayment_cache  = []
        self.borrower_cache   = []

        # Application form state (used in Applications tab for manual entry)
        self.application_fields = {
            "borrower_name":   tk.StringVar(),
            "business_type":   tk.StringVar(value="Retail"),
            "location":        tk.StringVar(),
            "monthly_income":  tk.StringVar(),
            "requested_amount":tk.StringVar(),
            "existing_debt":   tk.StringVar(value="0"),
            "repayment_months":tk.StringVar(value="12"),
            "purpose":         tk.StringVar(),
        }
        self.preview_labels = {}

        # Repayment form state
        self.status_filter      = tk.StringVar(value="All")
        self.repayment_choice   = tk.StringVar(value="Select an approved loan")
        self.repayment_amount   = tk.StringVar()
        self.repayment_date     = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.repayment_channel  = tk.StringVar(value="Cash")
        self.repayment_notes    = tk.StringVar()
        self.repayment_target_map = {}

        self.metric_labels = {}

        self._build_layout()
        self.refresh_all()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_layout(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=24, pady=(18, 10))

        title_block = tk.Frame(header, bg=BG)
        title_block.pack(side="left")
        ttk.Label(title_block, text="Admin Dashboard", style="Header.TLabel").pack(anchor="w")
        ttk.Label(
            title_block,
            text=f"Logged in as  {self.controller.current_user.get('username')}  ·  Manage applications, portfolio, and repayments.",
            style="SubHeader.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        actions = tk.Frame(header, bg=BG)
        actions.pack(side="right")
        make_action_button(actions, "Refresh Data",      self.refresh_all,         PRIMARY, 0, 0)
        make_action_button(actions, "DB Status",         self._show_db_status,     ACCENT,  0, 1)
        make_action_button(actions, "Portfolio Charts",  self._open_charts,        "#2563eb", 0, 2)
        make_action_button(actions, "Logout",            lambda: self.controller.logout(),   DANGER,  0, 3)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=24, pady=(0, 24))

        self.dashboard_tab   = tk.Frame(self.notebook, bg=BG)
        self.application_tab = tk.Frame(self.notebook, bg=BG)
        self.portfolio_tab   = tk.Frame(self.notebook, bg=BG)
        self.repayment_tab   = tk.Frame(self.notebook, bg=BG)

        self.notebook.add(self.dashboard_tab,   text="Dashboard")
        self.notebook.add(self.application_tab, text="New Application")
        self.notebook.add(self.portfolio_tab,   text="Portfolio")
        self.notebook.add(self.repayment_tab,   text="Repayments")

        self._build_dashboard_tab()
        self._build_application_tab()
        self._build_portfolio_tab()
        self._build_repayment_tab()

    # ── Dashboard tab ─────────────────────────────────────────────────────────

    def _build_dashboard_tab(self):
        cards_frame = tk.Frame(self.dashboard_tab, bg=BG)
        cards_frame.pack(fill="x", pady=(6, 14))

        metrics = [
            ("Applications",   "total_applications"),
            ("Active Loans",   "active_loans"),
            ("Total Disbursed","total_disbursed"),
            ("Outstanding",    "outstanding"),
            ("Collections",    "total_collected"),
            ("Average Score",  "average_score"),
        ]
        for index, (title, key) in enumerate(metrics):
            card = create_card(cards_frame)
            card.grid(row=index // 3, column=index % 3, padx=8, pady=8, sticky="nsew")
            cards_frame.grid_columnconfigure(index % 3, weight=1)
            ttk.Label(card, text=title, style="CardTitle.TLabel").pack(anchor="w", padx=16, pady=(16, 8))
            val = ttk.Label(card, text="--", style="CardValue.TLabel")
            val.pack(anchor="w", padx=16, pady=(0, 18))
            self.metric_labels[key] = val

        lower = tk.Frame(self.dashboard_tab, bg=BG)
        lower.pack(fill="both", expand=True)
        lower.grid_columnconfigure(0, weight=2)
        lower.grid_columnconfigure(1, weight=3)
        lower.grid_rowconfigure(0, weight=1)

        insight_card = create_card(lower)
        insight_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ttk.Label(insight_card, text="Portfolio Insights", style="CardTitle.TLabel").pack(anchor="w", padx=16, pady=(16, 6))
        self.insight_message = ttk.Label(
            insight_card, text="No portfolio data yet.",
            style="Body.TLabel", wraplength=340, justify="left"
        )
        self.insight_message.pack(fill="x", padx=16, pady=(0, 8))
        self.secondary_message = ttk.Label(
            insight_card,
            text="Use the New Application tab to capture borrower requests and auto-generate scores.",
            style="Body.TLabel", foreground=MUTED, wraplength=340, justify="left"
        )
        self.secondary_message.pack(fill="x", padx=16, pady=(0, 16))

        recent_card = create_card(lower)
        recent_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ttk.Label(recent_card, text="Recent Applications", style="CardTitle.TLabel").pack(anchor="w", padx=16, pady=(16, 6))
        columns = ("Borrower", "Business", "Amount", "Score", "Status")
        self.recent_tree = ttk.Treeview(recent_card, columns=columns, show="headings", height=10)
        for col in columns:
            self.recent_tree.heading(col, text=col)
            self.recent_tree.column(col, anchor="center")
        self.recent_tree.pack(fill="both", expand=True, padx=16, pady=(0, 16))

    # ── New Application tab (admin manually enters borrower data) ─────────────

    def _build_application_tab(self):
        container = tk.Frame(self.application_tab, bg=BG)
        container.pack(fill="both", expand=True, pady=(6, 0))
        container.grid_columnconfigure(0, weight=3)
        container.grid_columnconfigure(1, weight=2)
        container.grid_rowconfigure(0, weight=1)

        form_card    = create_card(container)
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        preview_card = create_card(container)
        preview_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ttk.Label(form_card, text="Borrower Application", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(16, 10))
        form_body = tk.Frame(form_card, bg=SURFACE)
        form_body.pack(fill="both", expand=True, padx=18, pady=(0, 18))

        field_specs = [
            ("Borrower Name",    "borrower_name"),
            ("Business Type",    "business_type"),
            ("Location",         "location"),
            ("Monthly Income",   "monthly_income"),
            ("Requested Amount", "requested_amount"),
            ("Existing Debt",    "existing_debt"),
            ("Repayment Months", "repayment_months"),
            ("Loan Purpose",     "purpose"),
        ]
        for row_idx, (label_text, key) in enumerate(field_specs):
            ttk.Label(form_body, text=label_text, style="Body.TLabel").grid(
                row=row_idx, column=0, sticky="w", pady=8, padx=(0, 14))
            if key == "business_type":
                widget = ttk.Combobox(
                    form_body, textvariable=self.application_fields[key],
                    values=["Retail", "Agriculture", "Food", "Services", "Artisan", "Transport", "Manufacturing"],
                    state="readonly",
                )
            else:
                widget = ttk.Entry(form_body, textvariable=self.application_fields[key])
            widget.grid(row=row_idx, column=1, sticky="ew", pady=8)
        form_body.grid_columnconfigure(1, weight=1)

        btn_row = tk.Frame(form_card, bg=SURFACE)
        btn_row.pack(fill="x", padx=18, pady=(0, 18))
        make_action_button(btn_row, "Preview Score",      self._preview_application,  PRIMARY,   0, 0)
        make_action_button(btn_row, "Submit Application", self._submit_application,   ACCENT,    0, 1)
        make_action_button(btn_row, "Clear Form",         self._clear_application,    "#6b7280", 0, 2)

        ttk.Label(preview_card, text="Credit Decision Preview", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(16, 10))
        preview_grid = tk.Frame(preview_card, bg=SURFACE)
        preview_grid.pack(fill="x", padx=18, pady=(0, 12))

        preview_specs = [
            ("Credit Score",         "score"),
            ("Risk Band",            "risk"),
            ("Recommended Decision", "decision"),
            ("Monthly Installment",  "installment"),
            ("Installment Load",     "affordability"),
        ]
        for row_idx, (title, key) in enumerate(preview_specs):
            ttk.Label(preview_grid, text=title, style="Body.TLabel").grid(
                row=row_idx, column=0, sticky="w", pady=8, padx=(0, 16))
            val = ttk.Label(preview_grid, text="--", style="Body.TLabel")
            val.grid(row=row_idx, column=1, sticky="w", pady=8)
            self.preview_labels[key] = val
        preview_grid.grid_columnconfigure(1, weight=1)

        ttk.Label(preview_card, text="Decision Notes", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(10, 6))
        self.preview_note = tk.Message(
            preview_card,
            text="Fill the form and click Preview Score to evaluate the application.",
            width=340, bg=SURFACE, fg=TEXT, font=("Segoe UI", 10),
        )
        self.preview_note.pack(fill="x", padx=18, pady=(0, 18))

    # ── Portfolio tab ─────────────────────────────────────────────────────────

    def _build_portfolio_tab(self):
        controls = tk.Frame(self.portfolio_tab, bg=BG)
        controls.pack(fill="x", pady=(6, 10))

        filter_group = tk.Frame(controls, bg=BG)
        filter_group.pack(side="left")
        ttk.Label(filter_group, text="Status Filter", style="SubHeader.TLabel").pack(side="left")
        filter_box = ttk.Combobox(
            filter_group, textvariable=self.status_filter,
            values=["All", "Approved", "Under Review", "Rejected", "Closed"],
            state="readonly", width=18,
        )
        filter_box.pack(side="left", padx=(10, 12))
        filter_box.bind("<<ComboboxSelected>>", lambda _e: self._populate_portfolio_tree())

        action_group = tk.Frame(controls, bg=BG)
        action_group.pack(side="right")
        make_action_button(action_group, "Approve Selected",    self._approve_selected,         PRIMARY, 0, 0)
        make_action_button(action_group, "Send To Repayments",  self._send_to_repayments,       ACCENT,  0, 1)
        make_action_button(action_group, "Delete Record",       self._delete_selected,          DANGER,  0, 2)

        card = create_card(self.portfolio_tab)
        card.pack(fill="both", expand=True)

        columns = ("Loan ID", "Borrower", "Business", "Amount", "Balance",
                   "Installment", "Score", "Risk", "Status", "Applied")
        self.portfolio_tree = ttk.Treeview(card, columns=columns, show="headings", height=18)
        widths = {
            "Loan ID": 150, "Borrower": 130, "Business": 110,
            "Amount": 100, "Balance": 100, "Installment": 110,
            "Score": 80, "Risk": 95, "Status": 110, "Applied": 110,
        }
        for col in columns:
            self.portfolio_tree.heading(col, text=col)
            self.portfolio_tree.column(col, anchor="center", width=widths[col])
        self.portfolio_tree.pack(fill="both", expand=True, padx=16, pady=(16, 10))
        self.portfolio_tree.bind("<<TreeviewSelect>>", self._on_portfolio_select)

        self.selection_summary = tk.Message(
            card, text="Select a portfolio record to see repayment-ready actions.",
            width=920, bg=SURFACE, fg=TEXT, font=("Segoe UI", 10),
        )
        self.selection_summary.pack(fill="x", padx=16, pady=(0, 16))

    # ── Repayment tab ─────────────────────────────────────────────────────────

    def _build_repayment_tab(self):
        loan_card = create_card(self.repayment_tab)
        loan_card.pack(fill="x", pady=(6, 12))

        ttk.Label(loan_card, text="Active Loan Repayment", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(16, 6))
        ctrl = tk.Frame(loan_card, bg=SURFACE)
        ctrl.pack(fill="x", padx=18, pady=(0, 10))

        ttk.Label(ctrl, text="Choose Loan", style="Body.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=8)
        self.repayment_target_box = ttk.Combobox(ctrl, textvariable=self.repayment_choice, state="readonly", width=42)
        self.repayment_target_box.grid(row=0, column=1, sticky="ew", pady=8)
        self.repayment_target_box.bind("<<ComboboxSelected>>", lambda _e: self._update_repayment_context())

        ttk.Label(ctrl, text="Amount",  style="Body.TLabel").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=8)
        ttk.Entry(ctrl, textvariable=self.repayment_amount).grid(row=1, column=1, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Date",    style="Body.TLabel").grid(row=2, column=0, sticky="w", padx=(0, 12), pady=8)
        ttk.Entry(ctrl, textvariable=self.repayment_date).grid(row=2, column=1, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Channel", style="Body.TLabel").grid(row=3, column=0, sticky="w", padx=(0, 12), pady=8)
        ttk.Combobox(
            ctrl, textvariable=self.repayment_channel,
            values=["Cash", "Bank Transfer", "UPI / Wallet", "Field Collection"],
            state="readonly",
        ).grid(row=3, column=1, sticky="ew", pady=8)
        ttk.Label(ctrl, text="Notes",   style="Body.TLabel").grid(row=4, column=0, sticky="w", padx=(0, 12), pady=8)
        ttk.Entry(ctrl, textvariable=self.repayment_notes).grid(row=4, column=1, sticky="ew", pady=8)
        ctrl.grid_columnconfigure(1, weight=1)

        action_row = tk.Frame(loan_card, bg=SURFACE)
        action_row.pack(fill="x", padx=18, pady=(0, 18))
        make_action_button(action_row, "Record Repayment", self._record_repayment,    PRIMARY,   0, 0)
        make_action_button(action_row, "Clear Entry",      self._clear_repayment,     "#6b7280", 0, 1)

        self.repayment_context = tk.Message(
            loan_card,
            text="Choose an approved loan to review its outstanding balance and collection history.",
            width=960, bg=SURFACE, fg=TEXT, font=("Segoe UI", 10),
        )
        self.repayment_context.pack(fill="x", padx=18, pady=(0, 16))

        history_card = create_card(self.repayment_tab)
        history_card.pack(fill="both", expand=True)
        ttk.Label(history_card, text="Repayment History", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(16, 6))
        columns = ("Date", "Borrower", "Amount", "Channel", "Balance After")
        self.repayment_tree = ttk.Treeview(history_card, columns=columns, show="headings", height=14)
        for col in columns:
            self.repayment_tree.heading(col, text=col)
            self.repayment_tree.column(col, anchor="center")
        self.repayment_tree.pack(fill="both", expand=True, padx=18, pady=(0, 18))

    # ── Data layer ────────────────────────────────────────────────────────────

    def _fetch_data(self):
        try:
            self.loan_cache      = list(loans.find().sort("created_at", -1))
            self.repayment_cache = list(repayments.find().sort("payment_date", -1))
            self.borrower_cache  = list(borrowers.find().sort("updated_at", -1))
            return True
        except PyMongoError:
            messagebox.showerror("Database Error", "Unable to load records. Check the MongoDB connection.")
            return False

    def refresh_all(self):
        if not self._fetch_data():
            return
        self._update_dashboard()
        self._populate_portfolio_tree()
        self._populate_repayment_targets()
        self._update_repayment_context()

    # ── Dashboard update ──────────────────────────────────────────────────────

    def _update_dashboard(self):
        metrics = calculate_portfolio_metrics(self.loan_cache, self.repayment_cache)
        self.metric_labels["total_applications"].configure(text=str(metrics["total_applications"]))
        self.metric_labels["active_loans"].configure(text=str(metrics["active_loans"]))
        self.metric_labels["total_disbursed"].configure(text=format_currency(metrics["total_disbursed"]))
        self.metric_labels["outstanding"].configure(text=format_currency(metrics["outstanding"]))
        self.metric_labels["total_collected"].configure(text=format_currency(metrics["total_collected"]))
        self.metric_labels["average_score"].configure(text=str(metrics["average_score"]))

        self.insight_message.configure(text=build_insights(self.loan_cache, metrics))
        self.secondary_message.configure(
            text=(
                f"{metrics['at_risk_loans']} active borrowers are flagged for closer follow-up. "
                f"Collection efficiency is {metrics['collection_efficiency']:.1f}%. "
                f"{backend_text_from_mode()}"
            )
        )
        self.recent_tree.delete(*self.recent_tree.get_children())
        for loan in self.loan_cache[:8]:
            self.recent_tree.insert("", "end", values=(
                loan.get("borrower_name", "--"),
                loan.get("business_type",  "--"),
                format_currency(loan.get("amount", 0)),
                loan.get("credit_score",   "--"),
                loan.get("status",         "--"),
            ))

    # ── Application form helpers ──────────────────────────────────────────────

    def _parse_application(self):
        try:
            borrower_name    = self.application_fields["borrower_name"].get().strip()
            location         = self.application_fields["location"].get().strip()
            purpose          = self.application_fields["purpose"].get().strip()
            business_type    = self.application_fields["business_type"].get().strip()
            monthly_income   = float(self.application_fields["monthly_income"].get())
            requested_amount = float(self.application_fields["requested_amount"].get())
            existing_debt    = float(self.application_fields["existing_debt"].get())
            repayment_months = int(self.application_fields["repayment_months"].get())
        except ValueError as exc:
            raise ValueError("Income, debt, amount, and repayment months must be numeric.") from exc

        if not borrower_name or not location or not purpose:
            raise ValueError("Borrower name, location, and loan purpose are required.")

        return LoanApplication(
            borrower_name=borrower_name, business_type=business_type,
            location=location, monthly_income=monthly_income,
            requested_amount=requested_amount, existing_debt=existing_debt,
            repayment_months=repayment_months, purpose=purpose,
        )

    def _preview_application(self):
        try:
            app = self._parse_application()
        except ValueError as exc:
            messagebox.showerror("Application Error", str(exc))
            return None

        installment_ratio = app.installment_to_income_ratio() * 100
        self.preview_labels["score"].configure(text=str(app.credit_score()))
        self.preview_labels["risk"].configure(text=app.risk_band())
        self.preview_labels["decision"].configure(text=app.recommended_status())
        self.preview_labels["installment"].configure(text=format_currency(app.monthly_installment()))
        self.preview_labels["affordability"].configure(text=f"{installment_ratio:.1f}% of income")
        self.preview_note.configure(text=app.summary_note())
        return app

    def _submit_application(self):
        app = self._preview_application()
        if not app:
            return
        timestamp = datetime.utcnow()
        loan_doc = {
            "borrower_name":      app.borrower_name,
            "account_username":   app.borrower_name,  # For admin entry, assume account matches name if any
            "business_type":      app.business_type,
            "location":           app.location,
            "purpose":            app.purpose,
            "income":             app.monthly_income,
            "existing_debt":      app.existing_debt,
            "amount":             app.requested_amount,
            "balance":            app.requested_amount if app.recommended_status() == "Approved" else 0,
            "term_months":        app.repayment_months,
            "monthly_installment":app.monthly_installment(),
            "credit_score":       app.credit_score(),
            "risk_band":          app.risk_band(),
            "status":             app.recommended_status(),
            "created_at":         timestamp,
        }
        try:
            loans.insert_one(loan_doc)
            messagebox.showinfo("Application Saved", f"Loan for {app.borrower_name} recorded as {app.recommended_status()}.")
            self._clear_application()
            self.refresh_all()
        except PyMongoError:
            messagebox.showerror("Database Error", "Could not save the application.")

    def _clear_application(self):
        for key, var in self.application_fields.items():
            defaults = {"business_type": "Retail", "existing_debt": "0", "repayment_months": "12"}
            var.set(defaults.get(key, ""))
        for lbl in self.preview_labels.values():
            lbl.configure(text="--")
        self.preview_note.configure(text="Fill the form and click Preview Score to evaluate the application.")

    # ── Portfolio helpers ─────────────────────────────────────────────────────

    def _populate_portfolio_tree(self):
        self.portfolio_tree.delete(*self.portfolio_tree.get_children())
        active_filter = self.status_filter.get()
        for loan in self.loan_cache:
            if active_filter != "All" and loan.get("status") != active_filter:
                continue
            created_at = loan.get("created_at")
            created_label = created_at.strftime("%Y-%m-%d") if isinstance(created_at, datetime) else "--"
            self.portfolio_tree.insert("", "end", values=(
                str(loan["_id"]),
                loan.get("borrower_name",     "--"),
                loan.get("business_type",     "--"),
                format_currency(loan.get("amount",              0)),
                format_currency(loan.get("balance",             0)),
                format_currency(loan.get("monthly_installment", 0)),
                loan.get("credit_score",      "--"),
                loan.get("risk_band",         "--"),
                loan.get("status",            "--"),
                created_label,
            ))

    def _get_selected_loan(self):
        selected = self.portfolio_tree.selection()
        if not selected:
            raise ValueError("Select a portfolio record first.")
        loan_id = self.portfolio_tree.item(selected[0], "values")[0]
        for loan in self.loan_cache:
            if str(loan["_id"]) == loan_id:
                return loan
        raise ValueError("The selected loan could not be found.")

    def _on_portfolio_select(self, _event=None):
        try:
            loan = self._get_selected_loan()
        except ValueError:
            return
        self.selection_summary.configure(
            text=(
                f"{loan.get('borrower_name', '--')}  |  {loan.get('business_type', '--')}  |  "
                f"Score {loan.get('credit_score', '--')}  |  Status {loan.get('status', '--')}  |  "
                f"Outstanding {format_currency(loan.get('balance', 0))}"
            )
        )

    def _approve_selected(self):
        try:
            loan = self._get_selected_loan()
        except ValueError as exc:
            messagebox.showerror("Selection Error", str(exc))
            return
        if loan.get("status") == "Approved":
            messagebox.showinfo("Already Approved", "This loan is already approved.")
            return
        if loan.get("status") == "Closed":
            messagebox.showinfo("Loan Closed", "Closed loans cannot be reactivated.")
            return
        try:
            loans.update_one(
                {"_id": loan["_id"]},
                {"$set": {
                    "status": "Approved",
                    "balance": loan.get("amount", 0) if float(loan.get("balance", 0)) == 0 else loan.get("balance"),
                }},
            )
        except PyMongoError:
            messagebox.showerror("Database Error", "Unable to update the selected loan.")
            return
        messagebox.showinfo("Loan Approved", "The application is now marked as Approved.")
        self.refresh_all()

    def _send_to_repayments(self):
        try:
            loan = self._get_selected_loan()
        except ValueError as exc:
            messagebox.showerror("Selection Error", str(exc))
            return
        if loan.get("status") != "Approved" or loan.get("balance", 0) <= 0:
            messagebox.showinfo("Not Available", "Only approved loans with outstanding balances can be repaid.")
            return
        for label, loan_id in self.repayment_target_map.items():
            if loan_id == str(loan["_id"]):
                self.repayment_choice.set(label)
                self.notebook.select(self.repayment_tab)
                self._update_repayment_context()
                return
        messagebox.showinfo("Not Available", "Refresh the data and try again.")

    def _delete_selected(self):
        try:
            loan = self._get_selected_loan()
        except ValueError as exc:
            messagebox.showerror("Selection Error", str(exc))
            return
        if not messagebox.askyesno("Delete Record", "Delete this loan and all its repayment history?"):
            return
        try:
            loans.delete_one({"_id": loan["_id"]})
            repayments.delete_many({"loan_id": str(loan["_id"])})
        except PyMongoError:
            messagebox.showerror("Database Error", "Unable to delete the selected record.")
            return
        self.refresh_all()

    # ── Repayment helpers ─────────────────────────────────────────────────────

    def _populate_repayment_targets(self):
        approved = [l for l in self.loan_cache if l.get("status") == "Approved" and l.get("balance", 0) > 0]
        choices = []
        self.repayment_target_map = {}
        for loan in approved:
            label = (
                f"{loan.get('borrower_name', '--')}  |  "
                f"{format_currency(loan.get('balance', 0))} outstanding  |  "
                f"Score {loan.get('credit_score', '--')}"
            )
            self.repayment_target_map[label] = str(loan["_id"])
            choices.append(label)
        self.repayment_target_box["values"] = choices
        if choices and self.repayment_choice.get() not in choices:
            self.repayment_choice.set(choices[0])
        elif not choices:
            self.repayment_choice.set("Select an approved loan")
        self._populate_repayment_history()

    def _get_repayment_loan(self):
        loan_id = self.repayment_target_map.get(self.repayment_choice.get())
        if not loan_id:
            return None
        for loan in self.loan_cache:
            if str(loan["_id"]) == loan_id:
                return loan
        return None

    def _update_repayment_context(self):
        loan = self._get_repayment_loan()
        if not loan:
            self.repayment_context.configure(
                text="Choose an approved loan to review its outstanding balance and collection history."
            )
            self._populate_repayment_history()
            return
        total_paid = loan.get("amount", 0) - loan.get("balance", 0)
        self.repayment_context.configure(
            text=(
                f"{loan.get('borrower_name', '--')}  |  Outstanding {format_currency(loan.get('balance', 0))}  |  "
                f"Collected {format_currency(total_paid)}  |  "
                f"Monthly installment {format_currency(loan.get('monthly_installment', 0))}  |  "
                f"Risk band {loan.get('risk_band', '--')}"
            )
        )
        self._populate_repayment_history()

    def _populate_repayment_history(self):
        self.repayment_tree.delete(*self.repayment_tree.get_children())
        selected_loan = self._get_repayment_loan()
        records = (
            [e for e in self.repayment_cache if e.get("loan_id") == str(selected_loan["_id"])]
            if selected_loan else self.repayment_cache
        )
        for entry in records[:50]:
            payment_date = entry.get("payment_date")
            date_label = payment_date.strftime("%Y-%m-%d") if isinstance(payment_date, datetime) else "--"
            self.repayment_tree.insert("", "end", values=(
                date_label,
                entry.get("borrower_name", "--"),
                format_currency(entry.get("amount", 0)),
                entry.get("channel", "--"),
                format_currency(entry.get("balance_after", 0)),
            ))

    def _clear_repayment(self):
        self.repayment_amount.set("")
        self.repayment_date.set(datetime.now().strftime("%Y-%m-%d"))
        self.repayment_channel.set("Cash")
        self.repayment_notes.set("")

    def _record_repayment(self):
        loan = self._get_repayment_loan()
        if not loan:
            messagebox.showerror("Repayment Error", "Choose an approved loan before recording a repayment.")
            return
        try:
            amount       = float(self.repayment_amount.get())
            payment_date = datetime.strptime(self.repayment_date.get(), "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Repayment Error", "Enter a valid amount and use date format YYYY-MM-DD.")
            return
        if amount <= 0:
            messagebox.showerror("Repayment Error", "Repayment amount must be greater than zero.")
            return
        if amount > loan.get("balance", 0):
            messagebox.showerror("Repayment Error", "Repayment amount cannot exceed the outstanding balance.")
            return

        new_balance = round(loan.get("balance", 0) - amount, 2)
        new_status  = "Closed" if new_balance == 0 else "Approved"
        repayment_doc = {
            "loan_id":      str(loan["_id"]),
            "borrower_name":loan.get("borrower_name", "--"),
            "amount":       amount,
            "payment_date": payment_date,
            "channel":      self.repayment_channel.get(),
            "notes":        self.repayment_notes.get().strip(),
            "balance_after":new_balance,
            "created_at":   datetime.utcnow(),
        }
        try:
            loans.update_one({"_id": loan["_id"]}, {"$set": {"balance": new_balance, "status": new_status}})
            repayments.insert_one(repayment_doc)
        except PyMongoError:
            messagebox.showerror("Database Error", "Unable to record the repayment.")
            return
        messagebox.showinfo(
            "Repayment Recorded",
            f"Repayment captured. Remaining balance is {format_currency(new_balance)}.",
        )
        self._clear_repayment()
        self.refresh_all()

    # ── Utility actions ───────────────────────────────────────────────────────

    def _open_charts(self):
        if not show_portfolio_charts(self.loan_cache):
            messagebox.showinfo("No Data", "Add loan applications before opening portfolio charts.")

    def _show_db_status(self):
        try:
            status = get_database_status()
        except PyMongoError as exc:
            messagebox.showerror("Database Status", f"Unable to read database status.\n\n{exc}")
            return
        backend_name = "Local MongoDB" if status["mode"] == "mongo" else "Unavailable"
        counts = status["counts"]
        summary = [
            f"Backend in use: {backend_name}",
            f"Status: {status['note']}",
            f"MongoDB URI configured: {'Yes' if status['mongo_uri_configured'] else 'No'}",
            f"Borrowers:   {counts['borrowers']}",
            f"Loans:       {counts['loans']}",
            f"Repayments:  {counts['repayments']}",
            f"Users:       {counts['users']}",
        ]
        if status["error"]:
            summary.append(f"Last connection error: {status['error']}")
        messagebox.showinfo("Database Status", "\n".join(summary))


# ── User / Borrower screen ────────────────────────────────────────────────────

class UserScreen(tk.Frame):
    """Borrower-facing view — Loan Application form and My Applications status tab."""

    def __init__(self, parent, controller):
        super().__init__(parent, bg=BG)
        self.controller = controller

        self.loan_cache = []
        self.application_fields = {
            "borrower_name":   tk.StringVar(value=controller.current_user.get("username", "")),
            "business_type":   tk.StringVar(value="Retail"),
            "location":        tk.StringVar(),
            "monthly_income":  tk.StringVar(),
            "requested_amount":tk.StringVar(),
            "existing_debt":   tk.StringVar(value="0"),
            "repayment_months":tk.StringVar(value="12"),
            "purpose":         tk.StringVar(),
        }
        self.preview_labels = {}

        self._build_ui()
        self.refresh_data()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_ui(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=24, pady=(18, 10))

        title_block = tk.Frame(header, bg=BG)
        title_block.pack(side="left")
        ttk.Label(title_block, text="Borrower Portal", style="Header.TLabel").pack(anchor="w")
        ttk.Label(
            title_block,
            text=f"Welcome, {self.controller.current_user.get('username')}!  Apply for a loan or check your application status.",
            style="SubHeader.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        actions = tk.Frame(header, bg=BG)
        actions.pack(side="right")
        make_action_button(actions, "Refresh",  self.refresh_data,       PRIMARY, 0, 0)
        make_action_button(actions, "Logout",   lambda: self.controller.logout(),  DANGER,  0, 1)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=24, pady=(0, 24))

        self.apply_tab  = tk.Frame(self.notebook, bg=BG)
        self.status_tab = tk.Frame(self.notebook, bg=BG)

        self.notebook.add(self.apply_tab,  text="Apply for Loan")
        self.notebook.add(self.status_tab, text="My Applications")

        self._build_apply_tab()
        self._build_status_tab()

    # ── Apply tab ─────────────────────────────────────────────────────────────

    def _build_apply_tab(self):
        container = tk.Frame(self.apply_tab, bg=BG)
        container.pack(fill="both", expand=True, pady=(6, 0))
        container.grid_columnconfigure(0, weight=3)
        container.grid_columnconfigure(1, weight=2)
        container.grid_rowconfigure(0, weight=1)

        form_card    = create_card(container)
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        preview_card = create_card(container)
        preview_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ttk.Label(form_card, text="Loan Application Form", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(16, 10))
        form_body = tk.Frame(form_card, bg=SURFACE)
        form_body.pack(fill="both", expand=True, padx=18, pady=(0, 18))

        field_specs = [
            ("Borrower Name",    "borrower_name"),
            ("Business Type",    "business_type"),
            ("Location",         "location"),
            ("Monthly Income",   "monthly_income"),
            ("Requested Amount", "requested_amount"),
            ("Existing Debt",    "existing_debt"),
            ("Repayment Months", "repayment_months"),
            ("Loan Purpose",     "purpose"),
        ]
        for row_idx, (label_text, key) in enumerate(field_specs):
            ttk.Label(form_body, text=label_text, style="Body.TLabel").grid(
                row=row_idx, column=0, sticky="w", pady=8, padx=(0, 14))
            if key == "business_type":
                widget = ttk.Combobox(
                    form_body, textvariable=self.application_fields[key],
                    values=["Retail", "Agriculture", "Food", "Services", "Artisan", "Transport", "Manufacturing"],
                    state="readonly",
                )
            else:
                widget = ttk.Entry(form_body, textvariable=self.application_fields[key])
            widget.grid(row=row_idx, column=1, sticky="ew", pady=8)
        form_body.grid_columnconfigure(1, weight=1)

        btn_row = tk.Frame(form_card, bg=SURFACE)
        btn_row.pack(fill="x", padx=18, pady=(0, 18))
        make_action_button(btn_row, "Preview Score",      self._preview_application,  PRIMARY,   0, 0)
        make_action_button(btn_row, "Submit Application", self._submit_application,   ACCENT,    0, 1)

        ttk.Label(preview_card, text="Credit Decision Preview", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(16, 10))
        preview_grid = tk.Frame(preview_card, bg=SURFACE)
        preview_grid.pack(fill="x", padx=18, pady=(0, 12))

        preview_specs = [
            ("Credit Score",         "score"),
            ("Risk Band",            "risk"),
            ("Recommended Decision", "decision"),
            ("Monthly Installment",  "installment"),
        ]
        for row_idx, (title, key) in enumerate(preview_specs):
            ttk.Label(preview_grid, text=title, style="Body.TLabel").grid(
                row=row_idx, column=0, sticky="w", pady=8, padx=(0, 16))
            val = ttk.Label(preview_grid, text="--", style="Body.TLabel")
            val.grid(row=row_idx, column=1, sticky="w", pady=8)
            self.preview_labels[key] = val
        preview_grid.grid_columnconfigure(1, weight=1)

        ttk.Label(preview_card, text="Decision Notes", style="CardTitle.TLabel").pack(anchor="w", padx=18, pady=(10, 6))
        self.preview_note = tk.Message(
            preview_card,
            text="Fill in your details and click Preview Score to see an instant credit estimate.",
            width=340, bg=SURFACE, fg=TEXT, font=("Segoe UI", 10),
        )
        self.preview_note.pack(fill="x", padx=18, pady=(0, 18))

    # ── Status tab ────────────────────────────────────────────────────────────

    def _build_status_tab(self):
        info_bar = tk.Frame(self.status_tab, bg=BG)
        info_bar.pack(fill="x", pady=(6, 4))
        tk.Label(
            info_bar,
            text="Only applications submitted under your username are shown here.",
            bg=BG, fg=MUTED, font=("Segoe UI", 10),
        ).pack(anchor="w")

        card = create_card(self.status_tab)
        card.pack(fill="both", expand=True, pady=(4, 10))

        columns = ("Loan ID", "Amount", "Balance", "Score", "Status", "Applied")
        self.status_tree = ttk.Treeview(card, columns=columns, show="headings", height=15)
        for col in columns:
            self.status_tree.heading(col, text=col)
            self.status_tree.column(col, anchor="center")
        self.status_tree.pack(fill="both", expand=True, padx=16, pady=16)

    # ── Data ──────────────────────────────────────────────────────────────────

    def refresh_data(self):
        try:
            username = self.controller.current_user.get("username")
            self.loan_cache = list(loans.find({"account_username": username}).sort("created_at", -1))
            self.status_tree.delete(*self.status_tree.get_children())
            for loan in self.loan_cache:
                created_at = loan.get("created_at")
                created_label = created_at.strftime("%Y-%m-%d") if isinstance(created_at, datetime) else "--"
                self.status_tree.insert("", "end", values=(
                    str(loan["_id"]),
                    format_currency(loan.get("amount",       0)),
                    format_currency(loan.get("balance",      0)),
                    loan.get("credit_score", "--"),
                    loan.get("status",       "--"),
                    created_label,
                ))
        except PyMongoError:
            messagebox.showerror("Database Error", "Unable to load your applications.")

    # ── Application helpers ───────────────────────────────────────────────────

    def _parse_application(self):
        try:
            borrower_name    = self.application_fields["borrower_name"].get().strip()
            location         = self.application_fields["location"].get().strip()
            purpose          = self.application_fields["purpose"].get().strip()
            business_type    = self.application_fields["business_type"].get().strip()
            monthly_income   = float(self.application_fields["monthly_income"].get())
            requested_amount = float(self.application_fields["requested_amount"].get())
            existing_debt    = float(self.application_fields["existing_debt"].get())
            repayment_months = int(self.application_fields["repayment_months"].get())
        except ValueError as exc:
            raise ValueError("Income, debt, amount, and repayment months must be numeric.") from exc

        if not borrower_name or not location or not purpose:
            raise ValueError("Borrower name, location, and loan purpose are required.")

        return LoanApplication(
            borrower_name=borrower_name, business_type=business_type,
            location=location, monthly_income=monthly_income,
            requested_amount=requested_amount, existing_debt=existing_debt,
            repayment_months=repayment_months, purpose=purpose,
        )

    def _preview_application(self):
        try:
            app = self._parse_application()
        except ValueError as exc:
            messagebox.showerror("Application Error", str(exc))
            return None
        self.preview_labels["score"].configure(text=str(app.credit_score()))
        self.preview_labels["risk"].configure(text=app.risk_band())
        self.preview_labels["decision"].configure(text=app.recommended_status())
        self.preview_labels["installment"].configure(text=format_currency(app.monthly_installment()))
        self.preview_note.configure(text=app.summary_note())
        return app

    def _submit_application(self):
        app = self._preview_application()
        if not app:
            return
        timestamp = datetime.utcnow()
        loan_doc = {
            "borrower_name":      app.borrower_name,
            "account_username":   self.controller.current_user.get("username"),
            "business_type":      app.business_type,
            "location":           app.location,
            "purpose":            app.purpose,
            "income":             app.monthly_income,
            "existing_debt":      app.existing_debt,
            "amount":             app.requested_amount,
            "balance":            0,                        # pending admin approval
            "term_months":        app.repayment_months,
            "monthly_installment":app.monthly_installment(),
            "credit_score":       app.credit_score(),
            "risk_band":          app.risk_band(),
            "status":             "Under Review",           # always starts under review for borrowers
            "created_at":         timestamp,
        }
        try:
            loans.insert_one(loan_doc)
            messagebox.showinfo(
                "Application Submitted",
                "Your application has been submitted and is Under Review.\n"
                "Check the 'My Applications' tab for status updates.",
            )
            self.refresh_data()
        except PyMongoError:
            messagebox.showerror("Database Error", "Could not submit your application. Please try again.")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    app = MainApp()
    app.mainloop()
