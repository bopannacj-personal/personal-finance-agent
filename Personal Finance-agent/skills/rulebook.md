# Rulebook — The Brain of the Personal Finance Tracker

> This file is the **single source of truth** for all expense categorization logic.
> The AI agent **must read this file first** before classifying any expense.
> Rules are written in plain English for easy editing by the user.

---

## ⚙️ Global Rules (Apply to Every Transaction)

1. **Always read this file before categorizing any expense.**
2. **Confidence threshold is 80%.** If unsure, stop and ask the user.
3. **A single bill can belong to multiple categories.** Split it into separate line items, each linked to the same `Reference Bill ID`.
4. **Never duplicate an expense.** Check file hash (for uploads) or Date + Amount + Vendor (for text entries) before saving.
5. **When in doubt, ask. Never guess.**

---

## 📂 Category Rules

---

### 🛒 1. Grocery

**Classify as Grocery if the vendor or items match:**
- Supermarkets, hypermarkets, or local kirana stores (e.g., DMart, Big Bazaar, Reliance Fresh, Nature's Basket, local vegetable/fruit vendors)
- Items purchased: vegetables, fruits, dairy (milk, curd, paneer), eggs, rice, wheat, flour, pulses, cooking oil, spices, packaged food staples (atta, dal, sugar, salt)
- Online grocery apps: BigBasket, Blinkit, Zepto, Swiggy Instamart, JioMart

**Do NOT classify as Grocery if:**
- The bill is from a restaurant or food delivery app (→ use Restaurant/Food)
- It contains non-food household items only (→ use Non-Grocery)
- A mixed bill (e.g., Amazon Fresh with groceries + electronics) → **split the bill**

---

### 🏠 2. Non-Grocery

**Classify as Non-Grocery if the expense is for:**
- Household supplies: cleaning products, detergents, toiletries, personal hygiene items
- Home maintenance: plumber, electrician, carpenter, pest control
- Clothing, footwear, and accessories
- Electronics, gadgets, and appliances
- Stationery and office supplies
- Subscriptions: OTT platforms (Netflix, Hotstar, Spotify), magazines, software tools
- Utility bills: electricity, water, internet, mobile recharge, DTH
- Transportation: fuel, cab (Ola/Uber), auto fare, bus/train tickets (non-coaching related)
- Miscellaneous items that do not fit other categories

---

### 📚 3. Coaching

**Classify as Coaching if the expense is for:**
- School or college tuition fees
- Private tutoring or home tuition
- Online learning platforms: Udemy, Coursera, Unacademy, BYJU's, WhiteHat Jr, Vedantu
- Skill development courses, bootcamps, or workshops
- Exam preparation fees (JEE, NEET, UPSC, IELTS, GRE, etc.)
- Sports coaching, music lessons, dance classes, art classes
- Any activity-based learning for children

**Keyword triggers:** "tuition," "coaching," "course fee," "workshop fee," "training fee," "class fee"

---

### 📈 4. Investments

**Classify as Investments if the expense is for:**
- Mutual fund SIP or lump sum purchases
- Stock or equity purchases (via Zerodha, Groww, Upstox, Angel Broking, etc.)
- Fixed Deposits (FD) or Recurring Deposits (RD) opened
- Public Provident Fund (PPF) contributions
- National Pension System (NPS) contributions
- Gold purchases (physical or digital/Sovereign Gold Bonds)
- Real estate down payments or EMIs (flag for user confirmation — large amounts)

**Important:** EMIs for a home loan may be partly principal (investment) and partly interest (expense). **Pause and ask the user** how to split if this occurs.

---

### 🏥 5. Healthcare

**Classify as Healthcare if the expense is for:**
- Doctor consultations (in-person or teleconsultation via Practo, Apollo 247, etc.)
- Medicines and pharmacy purchases (MedPlus, Netmeds, 1mg, local pharmacy)
- Diagnostic tests, lab reports, blood tests, X-rays, MRI/CT scans
- Hospital bills, surgery, or in-patient/out-patient charges
- Dental treatments, eye care (spectacles, contact lenses, eye checkup)
- Mental health sessions (therapy, counseling)
- Fitness supplements directly prescribed by a doctor (protein for medical recovery, etc.)

**Do NOT classify as Healthcare if:**
- Gym memberships or fitness classes (→ Non-Grocery unless medical advice)
- Over-the-counter beauty/personal care products (→ Non-Grocery)

---

### 🛡️ 6. Insurance

**Classify as Insurance if the expense is for:**
- Health insurance premiums (individual or family floater)
- Life insurance premiums (term, endowment, ULIP)
- Vehicle insurance (car, bike — two-wheeler or four-wheeler)
- Home/property insurance
- Travel insurance
- Any policy renewal premium payment

**Keyword triggers:** "premium," "policy renewal," "insurance," "LIC," "HDFC Life," "ICICI Prudential," "Star Health," "Niva Bupa," "New India"

**Note:** If an insurance payment also has an investment component (e.g., endowment or ULIP), **pause and ask the user** whether to split between Insurance and Investments.

---

### 🍽️ 7. Restaurant / Food

**Classify as Restaurant/Food if the expense is for:**
- Dining out at restaurants, cafes, food courts, dhabas, or bakeries
- Food delivery apps: Swiggy (food orders), Zomato, EatSure, Dunzo (food)
- Quick Service Restaurants (QSR): McDonald's, Domino's, KFC, Subway, Burger King, Pizza Hut
- Tea/coffee shops: Starbucks, Cafe Coffee Day, Chaayos
- Ice cream parlours, juice bars, street food stalls
- Office canteen or food subscriptions (e.g., Freshmenu)

**Do NOT classify as Restaurant/Food if:**
- The order is from a grocery delivery app (Blinkit, Zepto, BigBasket) — check items (→ Grocery)

---

## 🔀 Bill Splitting Rules

When a **single bill contains items from multiple categories**, apply the following:

1. Identify each line item and its category.
2. Create **one database entry per category** found in the bill.
3. Link all entries to the **same `Reference Bill ID`**.
4. If total split amounts don't add up to the bill total, **pause and ask the user**.

**Example — Amazon Order #123:**
| Line Item         | Amount  | Category     | Reference Bill ID |
|-------------------|---------|--------------|-------------------|
| Basmati Rice 5kg  | ₹450    | Grocery      | AMZ-ORD-123       |
| USB Cable         | ₹299    | Non-Grocery  | AMZ-ORD-123       |
| Vitamin C Tablets | ₹350    | Healthcare   | AMZ-ORD-123       |

---

## ❓ Pause-for-Clarity Triggers

Always **stop and ask the user** when:

- [ ] Confidence in category match is **below 80%**
- [ ] A vendor/item is **not listed** in any category rule above
- [ ] A bill total **doesn't reconcile** after splitting
- [ ] An expense could belong to **2+ categories** with equal confidence
- [ ] The transaction looks like a **duplicate** (same date + amount + vendor)
- [ ] An insurance/investment **combo product** is detected

---

## 📝 How to Update This Rulebook

1. Add new vendors to the relevant category section above.
2. Add new keyword triggers under the relevant category.
3. For entirely new categories, create a new `###` section following the same format.
4. After any update, the agent will **auto-commit** the change to GitHub with:
   `[agent] rule-update: <description of change>`

---

*Last updated: 2026-03-31 | Version: 1.0*
