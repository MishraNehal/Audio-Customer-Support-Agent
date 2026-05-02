"""
Knowledge Base — Zangoh Customer Support
=========================================
Single source of truth for all support documents.

To add a new topic:
    1. Append a dict to KNOWLEDGE_BASE with keys: title, category, content
    2. Restart the server — the agent will detect the new count and re-ingest.

Categories in use:
    shipping | returns | payment | warranty | support | orders | account | products
"""

from __future__ import annotations
from typing import List, Dict

# ──────────────────────────────────────────────────────────────────────────────
# Document store
# ──────────────────────────────────────────────────────────────────────────────

KNOWLEDGE_BASE: List[Dict[str, str]] = [
    # ── Shipping ──────────────────────────────────────────────────────────────
    {
        "title": "Shipping Methods & Timeframes",
        "category": "shipping",
        "content": (
            "We offer three shipping options. Standard Shipping takes 5–7 business days "
            "and is free on orders over $50, otherwise $4.99. Express Shipping takes 2–3 "
            "business days for $12.99. Next-Day Shipping delivers the following business "
            "day for $24.99. All orders placed before 2 PM EST ship the same day. "
            "Tracking numbers are emailed within 24 hours of dispatch."
        ),
    },
    {
        "title": "International Shipping",
        "category": "shipping",
        "content": (
            "We ship to over 50 countries worldwide. International Standard Shipping takes "
            "10–21 business days and costs $14.99. International Express Shipping takes "
            "5–7 business days and costs $39.99. Customers are responsible for any import "
            "duties or customs fees charged by their country. We are not liable for delays "
            "caused by customs processing."
        ),
    },
    {
        "title": "Order Tracking",
        "category": "shipping",
        "content": (
            "You can track your order by visiting our website and clicking 'Track Order' in "
            "the top navigation bar, or by logging into your account and viewing Order History. "
            "A tracking number is sent via email once your order ships. If you haven't received "
            "a tracking email within 48 hours of ordering, please check your spam folder or "
            "contact support at support@zangoh.com."
        ),
    },

    # ── Returns & Exchanges ───────────────────────────────────────────────────
    {
        "title": "Return Policy",
        "category": "returns",
        "content": (
            "We offer a 30-day return policy from the date of delivery. Items must be unused, "
            "unwashed, and returned in their original packaging with all tags attached. "
            "To initiate a return, log into your account and go to Order History, then click "
            "'Request Return'. Approved returns receive a prepaid shipping label via email "
            "within 1 business day. Refunds are processed within 5–7 business days of us "
            "receiving the returned item and are issued to the original payment method."
        ),
    },
    {
        "title": "Exchange Policy",
        "category": "returns",
        "content": (
            "Exchanges are accepted within 30 days of delivery for a different size or color "
            "of the same product. To request an exchange, contact our support team via live "
            "chat or email at support@zangoh.com with your order number and preferred "
            "replacement. We will ship the replacement once we receive your original item. "
            "Exchanges are free of charge for domestic orders."
        ),
    },

    # ── Payment & Billing ─────────────────────────────────────────────────────
    {
        "title": "Accepted Payment Methods",
        "category": "payment",
        "content": (
            "We accept Visa, Mastercard, American Express, Discover, PayPal, Apple Pay, "
            "Google Pay, and Klarna (buy now, pay later in 4 interest-free installments). "
            "All transactions are secured with 256-bit SSL encryption. We do not store your "
            "full card details on our servers. Invoices and receipts are emailed automatically "
            "after each purchase."
        ),
    },
    {
        "title": "Billing & Charges",
        "category": "payment",
        "content": (
            "Your card is charged at the time of order placement, not at shipment. If an item "
            "is out of stock after you order, we will issue a full refund within 3–5 business "
            "days. For subscription orders, billing occurs on the same date each cycle. "
            "You can update your payment method at any time under Account Settings → Billing."
        ),
    },
    {
        "title": "Discount Codes & Promotions",
        "category": "payment",
        "content": (
            "Discount codes can be entered at checkout in the 'Promo Code' field. Only one "
            "code can be applied per order. Codes cannot be combined with other offers unless "
            "explicitly stated. Sale prices are applied automatically — no code needed. "
            "Expired codes cannot be reactivated. If your valid code is not working, contact "
            "support with a screenshot of the error."
        ),
    },

    # ── Warranty ──────────────────────────────────────────────────────────────
    {
        "title": "Warranty Coverage",
        "category": "warranty",
        "content": (
            "All products come with a 1-year limited warranty against manufacturing defects "
            "and hardware failures under normal use. The warranty does not cover physical "
            "damage, water damage, unauthorized modifications, or normal wear and tear. "
            "To make a warranty claim, email support@zangoh.com with your order number, "
            "a description of the defect, and clear photos. We respond within 2 business days."
        ),
    },

    # ── Customer Support ──────────────────────────────────────────────────────
    {
        "title": "Contact & Support Hours",
        "category": "support",
        "content": (
            "Customer support is available Monday–Friday, 9 AM–6 PM EST. "
            "You can reach us via: live chat on our website (avg. response under 3 minutes), "
            "email at support@zangoh.com (responses within 24 hours), "
            "or phone at 1-800-555-0199. "
            "For urgent hardware issues outside business hours, use our 24/7 automated "
            "troubleshooting tool on the support page."
        ),
    },

    # ── Orders ────────────────────────────────────────────────────────────────
    {
        "title": "Order Cancellation",
        "category": "orders",
        "content": (
            "Orders can be cancelled within 1 hour of placement if they have not yet entered "
            "processing. To cancel, go to Order History and click 'Cancel Order'. If the "
            "cancellation window has passed, wait for delivery and then submit a return request. "
            "Cancellation refunds are processed within 3–5 business days to your original "
            "payment method."
        ),
    },

    # ── Account ───────────────────────────────────────────────────────────────
    {
        "title": "Account Management",
        "category": "account",
        "content": (
            "Manage your account at account.zangoh.com. Features include: viewing order history "
            "and invoices, updating shipping address or payment method, changing password or "
            "email, enabling two-factor authentication, managing email notification preferences, "
            "and deleting your account. For access issues, use 'Forgot Password' or contact "
            "support."
        ),
    },
    {
        "title": "Loyalty Rewards Program",
        "category": "account",
        "content": (
            "Our rewards program, Zangoh Points, gives 1 point per $1 spent. Points can be "
            "redeemed at checkout — 100 points = $1 discount. Bonus points: 200 on your "
            "birthday, 50 per verified product review. Points expire after 12 months of "
            "account inactivity. Your balance is visible in your account dashboard."
        ),
    },
    {
        "title": "Privacy & Data Policy",
        "category": "account",
        "content": (
            "We collect only the information needed to process orders and improve our service. "
            "We never sell personal data to third parties. You can request a full data export "
            "or submit a deletion request by emailing privacy@zangoh.com. We are fully "
            "GDPR and CCPA compliant. Full details at zangoh.com/privacy."
        ),
    },

    # ── Products ──────────────────────────────────────────────────────────────
    {
        "title": "Product Availability & Pre-Orders",
        "category": "products",
        "content": (
            "Out-of-stock items show a 'Notify Me' button — enter your email to be alerted "
            "when back in stock. Pre-order items display an estimated ship date on the product "
            "page. Pre-order charges are placed at the time of order. If a pre-order is delayed "
            "more than 30 days beyond the original estimate, you may request a full refund."
        ),
    },
]


# ──────────────────────────────────────────────────────────────────────────────
# Helpers used by the agent
# ──────────────────────────────────────────────────────────────────────────────

def get_all_documents() -> List[Dict[str, str]]:
    """Return all knowledge base documents."""
    return KNOWLEDGE_BASE


def get_document_count() -> int:
    """Return total number of documents."""
    return len(KNOWLEDGE_BASE)


def get_categories() -> List[str]:
    """Return sorted list of unique categories."""
    return sorted({doc["category"] for doc in KNOWLEDGE_BASE})


def get_documents_by_category(category: str) -> List[Dict[str, str]]:
    """Return all documents belonging to a given category."""
    return [doc for doc in KNOWLEDGE_BASE if doc["category"] == category]