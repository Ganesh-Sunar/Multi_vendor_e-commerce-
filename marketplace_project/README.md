# Multi-Vendor Marketplace (Django)

A multi-vendor e-commerce marketplace with three roles (**Admin, Vendor, Customer**), a database-backed cart,
**Cash on Delivery + eSewa** checkout, dashboards, and Render + PostgreSQL deployment.

## Features
| Area | What is implemented |
|---|---|
| Auth | Register (customer / vendor), login, logout, password reset (email), password change, profile + profile image |
| Roles & security | Custom `User.role`, `role_required` decorator, approved-vendor guard, ownership checks (vendors/customers only reach their own data), CSRF everywhere, POST-only state changes, nobody can self-register as admin |
| Vendors | Shop profile, logo upload, **admin approval workflow** (pending / approved / rejected), public storefront page |
| Products | Category CRUD (admin), product CRUD (vendor, own products only), main image + gallery, price, stock, description, hide/show (admin moderation) |
| Marketplace | Listing, detail page, search, filter (category / vendor / price range), sort, pagination (filters kept across pages) |
| Cart | Add, update quantity, remove, summary, navbar badge; stock-aware |
| Orders | Checkout, order history/detail, cancel (stock restored), per-vendor order items with status updates, admin order monitoring (filter by status / payment method) |
| Payments | COD (marked paid when delivered) and **eSewa ePay v2** with HMAC-SHA256 signature, signature verification of the response, amount check, server-to-server status check, stored transaction details, retry on failure |
| Dashboards | Admin (users, vendors, revenue, orders by status, pending vendors), Vendor (sales, units, low stock, recent items), Customer (orders, spend) |
| Performance | `select_related`, `prefetch_related`, `aggregate`/`annotate`, pagination everywhere, DB index on product listing, row locking (`select_for_update`) at checkout |
| Deployment | `render.yaml` blueprint, `build.sh`, WhiteNoise static files, Gunicorn, `DATABASE_URL` for PostgreSQL, HTTPS/HSTS/secure-cookie settings when `DEBUG=False` |

## Project structure
```
config/            settings, root urls, wsgi
apps/accounts/     custom User, auth views, role permissions
apps/vendors/      VendorProfile, approval workflow, approved_vendor_required
apps/catalog/      Category, Product, ProductImage, listing/search, vendor + admin CRUD
apps/cart/         Cart, CartItem, context processor
apps/orders/       Order, OrderItem, checkout service, vendor/admin order views, tests
apps/payments/     Payment model, eSewa helpers (esewa.py), success/failure views
apps/dashboards/   3 dashboards, `seed_demo` command
templates/         all HTML (Bootstrap 5 via CDN)
```

## Run locally (Windows / macOS / Linux, Python 3.12)
```bash
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # macOS/Linux: cp .env.example .env
python manage.py migrate
python manage.py seed_demo       # optional demo data
python manage.py runserver
```
Open http://127.0.0.1:8000

Demo logins created by `seed_demo` (password `Demo@12345`):
`admin` (admin) · `techhub` and `himalayanwear` (approved vendors) · `customer1` (customer).
Or create your own admin: `python manage.py createsuperuser`.

Run the tests: `python manage.py test` (25 tests: roles, ownership, cart, checkout, eSewa verification, dashboards).

## Environment variables
| Variable | Purpose | Example |
|---|---|---|
| `DJANGO_SECRET_KEY` | Required. Long random string | `python -c "import secrets;print(secrets.token_urlsafe(50))"` |
| `DJANGO_DEBUG` | `True` locally, `False` in production | `False` |
| `DJANGO_ALLOWED_HOSTS` | Comma separated hosts (Render host is added automatically) | `127.0.0.1,localhost` |
| `DATABASE_URL` | PostgreSQL URL. Empty = local SQLite | `postgres://user:pass@host/db` |
| `SITE_URL` | Public base URL, used to build eSewa success/failure URLs | `https://your-app.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | Extra trusted origins (Render host is added automatically) | |
| `ESEWA_ENV` | `test` (sandbox) or `live` | `test` |
| `ESEWA_PRODUCT_CODE` | Merchant code. Sandbox: `EPAYTEST` | |
| `ESEWA_SECRET_KEY` | Signing secret. Sandbox value is in `.env.example` (public eSewa test key) | |
| `EMAIL_BACKEND` / `EMAIL_HOST` / `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Password-reset email. Default prints to the terminal | |
| `ADMIN_USERNAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Auto-create first admin on deploy (Render free has no shell) | |
| `MEDIA_ROOT` | Folder for uploads (point to a Render disk if you have one) | `/var/data/media` |

## eSewa payment setup
Follows eSewa **ePay v2** (https://developer.esewa.com.np/pages/Epay-V2).

1. **Sandbox (default):** nothing to register. `ESEWA_ENV=test`, product code `EPAYTEST`, and the public test secret key from eSewa's docs are already in `.env.example`.
   Test wallet from the eSewa docs: eSewa ID `9806800001` (…`2`–`5`), password `Nepal@123`, MPIN `1122`, OTP `123456`.
   Please re-check these on the developer site in case eSewa changed them.
2. **Flow implemented:**
   - Checkout creates the order (stock reserved) and a `Payment` row, then `/payments/esewa/start/<order>/` builds the signed form
     (`total_amount,transaction_uuid,product_code` signed with HMAC-SHA256, base64) and auto-POSTs it to eSewa.
   - eSewa redirects the browser to `/payments/esewa/success/?data=<base64 JSON>`.
   - The server **verifies** (a) the response signature, (b) `status == COMPLETE`, (c) product code, (d) amount equals the order total, and (e) calls eSewa's status-check API.
     Only then is the order marked `paid` and `transaction_code`, `transaction_uuid` and the full raw response are stored on `Payment`.
   - Failure/cancel sends the customer back to the order, where they can **retry** (a fresh `transaction_uuid` each attempt) or cancel (stock is restored).
3. **Going live:** get merchant credentials from eSewa, then set `ESEWA_ENV=live`, `ESEWA_PRODUCT_CODE`, `ESEWA_SECRET_KEY` and `SITE_URL` (must be public HTTPS).
4. Note: eSewa must be able to redirect to your `SITE_URL`, so for local testing the sandbox works with `http://127.0.0.1:8000` because the redirect happens in *your* browser.

## Deploy on Render (PostgreSQL)
1. Push this folder to a GitHub repo (`.env`, `db.sqlite3`, `media/` are git-ignored).
2. Render dashboard → **New + → Blueprint** → pick the repo. `render.yaml` creates the web service **and** a free PostgreSQL database and wires `DATABASE_URL`.
3. When asked, enter `ADMIN_PASSWORD` (the admin account is created automatically on first deploy by `build.sh`).
4. After the first deploy, open **Environment** and set `SITE_URL` to your `https://<name>.onrender.com` URL (needed for eSewa redirects), then redeploy.
5. Visit the site, log in as admin, add categories, approve vendors.

Manual alternative (no Blueprint): Web Service → Build `bash build.sh` → Start `gunicorn config.wsgi:application` → add the env vars above.

### Media files in production
Render's free web service has an **ephemeral disk**: uploaded images disappear on each redeploy. Options: (a) attach a paid Render Disk and set `MEDIA_ROOT` to its mount path, or
(b) switch `STORAGES["default"]` to S3/Cloudinary via `django-storages`. Mention this limitation honestly when presenting the project.

### Free-plan notes
Render free services sleep after inactivity (first request is slow) and the free PostgreSQL database expires after a limited period; check Render's current free-tier terms.

## Security checklist (for your defence)
- Role checks on every protected view (`role_required`, `approved_vendor_required`); unauthenticated → login, wrong role → 403.
- Ownership validation by **querying with the owner filter** (e.g. `get_object_or_404(Product, pk=pk, vendor=request.user.vendor_profile)`) so other users' objects return 404.
- Vendor of a new product is set server-side, never taken from the form.
- State-changing actions are POST + CSRF protected; logout is POST.
- eSewa responses are never trusted without HMAC verification + amount check + status API check; operations are idempotent on refresh.
- Secrets only from environment variables; production refuses to start without `DJANGO_SECRET_KEY`; HTTPS redirect, secure cookies, HSTS when `DEBUG=False`.
- Order items snapshot product name/price so later edits don't rewrite history; products in past orders can't be deleted (deactivate instead).

## Possible future improvements
Product reviews, coupon codes, vendor payouts/commission, REST API (DRF), image thumbnails, email notifications on order status, S3 media storage.
