# Phase 4: Responsive Design + Auth Logic Fix

**Status:** Completed  
**Goal:** Make the site fully responsive (mobile-first) and fix auth logic (separate customer from admin, secure admin creation, proper signup/login flow).

---

## 1. Responsive Design (CSS)

### What changes
- `app/static/css/base.css` — Rewrite with mobile-first media queries
- Navigation: hamburger menu on mobile, dropdown on desktop
- Product grid: 1 column on mobile, 2 on tablet, 4 on desktop
- Cart/checkout tables: scrollable on mobile, stacked layout on small screens
- Forms: full-width on mobile, max-width on desktop
- Modals: full-width on mobile, centered on desktop
- Buttons: full-width on mobile
- Footer: stacked on mobile, horizontal on desktop

### Breakpoints
- Mobile: < 768px
- Tablet: 768px – 1024px
- Desktop: > 1024px

---

## 2. Auth Logic Fix (Customer vs Admin)

### Current problems
| Issue | Why it's broken |
|-------|-----------------|
| Only `Admin` model exists | No separate customer accounts |
| `/auth/arson` open admin registration | Anyone can create admin accounts — security risk |
| `current_user` is always Admin | Cart/orders linked to Admin, not Customer |
| No customer signup/login | Customers can't create accounts |

### What changes
**New `Customer` model** (`app/models.py`):
- `id`, `username`, `email`, `password_hash`, `created_at`
- Inherits `UserMixin` for Flask-Login
- Separate `load_user` for customers

**New auth blueprint routes** (`app/auth/routes.py`):
- `/auth/customer/register` — Customer signup (GET/POST)
- `/auth/customer/login` — Customer login (GET/POST)
- `/auth/customer/logout` — Customer logout
- `/auth/admin/login` — Admin login (existing, keep)
- `/auth/admin/logout` — Admin logout (existing, keep)
- Remove `/auth/arson` open admin registration — replace with secure admin creation via CLI or database only

**Customer registration form** (`app/auth/forms.py`):
- `CustomerRegisterForm`: username, email, password, confirm_password
- `CustomerLoginForm`: username/email, password

**Cart/Order updates**:
- Cart links to `Customer.id` when logged in, `session_id` when guest
- On customer login, merge guest cart into customer cart
- Orders link to `Customer.id` (nullable for guest checkout)

**Templates**:
- `app/templates/auth/customer_register.html` — Customer signup
- `app/templates/auth/customer_login.html` — Customer login
- Update `base.html` nav: show "Register/Login" for customers, "Admin Login" for admin
- Update product pages: "Add to Cart" works for both guests and customers

---

## 3. File Changes

| File | Action |
|------|--------|
| `app/static/css/base.css` | Rewrite for mobile-first responsive design |
| `app/models.py` | Add `Customer` model, update Cart/Order to reference Customer |
| `app/auth/forms.py` | Add `CustomerRegisterForm`, `CustomerLoginForm` |
| `app/auth/routes.py` | Add customer register/login/logout routes, remove `/arson` |
| `app/__init__.py` | Add customer user_loader, register customer login view |
| `app/customer/routes.py` | Update cart to use Customer model, merge guest cart on login |
| `app/templates/base.html` | Update nav for customer login/register links |
| `app/templates/auth/customer_register.html` | New customer signup template |
| `app/templates/auth/customer_login.html` | New customer login template |
| `app/templates/main/product_detail.html` | Update buy buttons for customer flow |
| `app/templates/main/products.html` | Update product cards for customer flow |

---

## 4. Verification

- Site renders correctly on mobile (375px), tablet (768px), desktop (1920px)
- Customer can register, login, logout
- Admin can login, logout
- Cart works for guests and logged-in customers
- Guest cart merges into customer cart on login
- Orders linked to correct customer
- `/auth/arson` removed (no open admin registration)

---

## Approval needed

Reply "Approved" and I'll start implementing. Nothing is built until you say so.
