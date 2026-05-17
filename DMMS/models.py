from dataclasses import dataclass


@dataclass
class LoanApplication:
    borrower_name: str
    business_type: str
    location: str
    monthly_income: float
    requested_amount: float
    existing_debt: float
    repayment_months: int
    purpose: str

    def monthly_installment(self) -> float:
        return round(self.requested_amount / max(self.repayment_months, 1), 2)

    def debt_to_income_ratio(self) -> float:
        return self.existing_debt / max(self.monthly_income, 1)

    def installment_to_income_ratio(self) -> float:
        return self.monthly_installment() / max(self.monthly_income, 1)

    def credit_score(self) -> int:
        score = 480
        score += min(self.monthly_income / 250, 170)
        score -= min(self.debt_to_income_ratio() * 220, 180)
        score -= min(self.installment_to_income_ratio() * 260, 210)

        if self.business_type.strip():
            score += 25
        if self.location.strip():
            score += 15
        if self.purpose.strip():
            score += 20

        if self.repayment_months <= 12:
            score += 35
        elif self.repayment_months <= 18:
            score += 15
        else:
            score -= 20

        return int(max(300, min(900, round(score))))

    def risk_band(self) -> str:
        score = self.credit_score()
        if score >= 760:
            return "Prime"
        if score >= 680:
            return "Stable"
        if score >= 600:
            return "Moderate"
        if score >= 520:
            return "Caution"
        return "High Risk"

    def recommended_status(self) -> str:
        score = self.credit_score()
        installment_ratio = self.installment_to_income_ratio()
        debt_ratio = self.debt_to_income_ratio()

        if score >= 700 and installment_ratio <= 0.35 and debt_ratio <= 0.45:
            return "Approved"
        if score >= 560 and installment_ratio <= 0.5:
            return "Under Review"
        return "Rejected"

    def summary_note(self) -> str:
        installment_ratio = self.installment_to_income_ratio() * 100
        debt_ratio = self.debt_to_income_ratio() * 100

        if self.recommended_status() == "Approved":
            return (
                f"Healthy affordability with installment load at {installment_ratio:.1f}% "
                f"of monthly income and existing debt ratio at {debt_ratio:.1f}%."
            )

        if self.recommended_status() == "Under Review":
            return (
                f"Borderline application. Manual review is recommended because the "
                f"repayment load is {installment_ratio:.1f}% of monthly income."
            )

        return (
            f"High repayment stress detected. Existing debt is {debt_ratio:.1f}% of "
            f"monthly income and the requested loan needs restructuring."
        )
