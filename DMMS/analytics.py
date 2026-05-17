from collections import Counter
from statistics import mean

import matplotlib.pyplot as plt


def calculate_portfolio_metrics(loan_records, repayment_records):
    total_applications = len(loan_records)
    approved_loans = [loan for loan in loan_records if loan.get("status") in {"Approved", "Closed"}]
    active_loans = [loan for loan in loan_records if loan.get("status") == "Approved"]
    at_risk_loans = [
        loan for loan in active_loans
        if loan.get("risk_band") in {"Caution", "High Risk"}
    ]

    total_disbursed = sum(loan.get("amount", 0) for loan in approved_loans)
    outstanding = sum(loan.get("balance", 0) for loan in active_loans)
    total_collected = sum(entry.get("amount", 0) for entry in repayment_records)
    average_score = round(
        mean(loan.get("credit_score", 0) for loan in loan_records),
        1,
    ) if loan_records else 0
    approval_rate = round((len(approved_loans) / total_applications) * 100, 1) if total_applications else 0
    collection_efficiency = round((total_collected / total_disbursed) * 100, 1) if total_disbursed else 0

    return {
        "total_applications": total_applications,
        "active_loans": len(active_loans),
        "total_disbursed": total_disbursed,
        "outstanding": outstanding,
        "total_collected": total_collected,
        "average_score": average_score,
        "approval_rate": approval_rate,
        "collection_efficiency": collection_efficiency,
        "at_risk_loans": len(at_risk_loans),
    }


def build_insights(loan_records, metrics):
    if not loan_records:
        return "No applications yet. Add a borrower application to start building the portfolio."

    risk_counts = Counter(loan.get("risk_band", "Unknown") for loan in loan_records)
    dominant_risk = risk_counts.most_common(1)[0][0]

    return (
        f"Approval rate is {metrics['approval_rate']:.1f}% across {metrics['total_applications']} applications. "
        f"Collection efficiency is {metrics['collection_efficiency']:.1f}% with "
        f"{metrics['at_risk_loans']} active borrowers needing closer follow-up. "
        f"Most applications currently fall in the {dominant_risk} risk segment."
    )


def show_portfolio_charts(loan_records):
    if not loan_records:
        return False

    status_counts = Counter(loan.get("status", "Unknown") for loan in loan_records)
    risk_counts = Counter(loan.get("risk_band", "Unknown") for loan in loan_records)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    fig.patch.set_facecolor("#f7f4ee")

    axes[0].bar(status_counts.keys(), status_counts.values(), color=["#0f766e", "#f59e0b", "#dc2626", "#1d4ed8"])
    axes[0].set_title("Loan Status Distribution")
    axes[0].set_xlabel("Status")
    axes[0].set_ylabel("Applications")

    axes[1].pie(
        risk_counts.values(),
        labels=risk_counts.keys(),
        autopct="%1.1f%%",
        startangle=90,
        colors=["#0f766e", "#2563eb", "#f59e0b", "#fb7185", "#dc2626"],
    )
    axes[1].set_title("Borrower Risk Mix")

    plt.tight_layout()
    plt.show()
    return True
