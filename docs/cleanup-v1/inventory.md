# Cleanup v1 inventory - checkpoint 07/11/2026

**Status: structural/source inventory started; INV-02/03/04 not fully accepted.** The tables below come from the Flask registry, SQLAlchemy metadata and literal source references, not production traffic. No real rows, credentials or tokens are recorded.

UI/non-API routes: **51**. API routes: **269**. Model tables: **69**. Source Alembic head: `20261107_0028`.

Updated evidence: [UI route handlers](ui-renderers.md), [API guards/runtime references/tests](api-consumers.md), [read-only column/FK/index matrix](schema-matrix.md), [manual renderer/consumer decisions](architecture-and-retirement.md). Reproduce source maps with `python scripts/cleanup_inventory.py`; schema inspection with `python scripts/audit_schema.py --output <report.json>`. Generated reference matches are not proof of complete dynamic/external traffic coverage.

## UI

Admin: React shell with Jinja fallback through `app/ui_assets.py`. Employee/operations: `operations/portal.html`. Public/auth/customer still use Jinja with Vite enhancement. A blank literal-template field means a helper, redirect or technical resource, not unused code.

| URL | Method | Endpoint | Literal templates | Decision |
|---|---|---|---|---|
| `/` | GET | `customer.index` | `customer/index.html` | Keep; parity/fallback review pending |
| `/admin/<path:unknown_path>` | GET | `admin_pages.unknown_admin_page` | Helper/redirect; inspect caller | Keep; parity/fallback review pending |
| `/admin/appointments` | GET | `admin_pages.admin_appointments_page` | `admin/appointments.html` | Keep; parity/fallback review pending |
| `/admin/approve-shifts` | GET | `admin_pages.approve_shifts_page` | `admin/approve_shifts.html` | Keep; parity/fallback review pending |
| `/admin/chat` | GET | `admin_pages.admin_chat_page` | `admin/chat.html` | Keep; parity/fallback review pending |
| `/admin/crm` | GET | `admin_pages.crm_page` | `operations/portal.html` | Keep; parity/fallback review pending |
| `/admin/customers` | GET | `admin_pages.admin_customers_page` | `admin/customers.html` | Keep; parity/fallback review pending |
| `/admin/dashboard` | GET | `admin_pages.admin_dashboard_page` | `admin/dashboard.html` | Keep; parity/fallback review pending |
| `/admin/invoices` | GET | `admin_pages.admin_invoices_page` | `admin/invoices.html` | Keep; parity/fallback review pending |
| `/admin/login` | GET | `admin_pages.admin_login_page` | `admin/login.html` | Keep; parity/fallback review pending |
| `/admin/loyalty` | GET | `admin_loyalty.page` | `admin/loyalty.html` | Keep; parity/fallback review pending |
| `/admin/my-salary` | GET | `admin_pages.staff_salary_page` | `admin/my_salary.html` | Keep; parity/fallback review pending |
| `/admin/my-schedule` | GET | `admin_pages.staff_schedule_page` | `admin/my_schedule.html` | Keep; parity/fallback review pending |
| `/admin/operations` | GET | `operations.portal` | `operations/portal.html` | Keep; parity/fallback review pending |
| `/admin/operations/<path:screen>` | GET | `operations.portal` | `operations/portal.html` | Keep; parity/fallback review pending |
| `/admin/package-sales` | GET | `packages.package_sales_page` | `admin/package_sales.html` | Keep; parity/fallback review pending |
| `/admin/packages` | GET | `packages.admin_package_page` | `admin/packages.html` | Keep; parity/fallback review pending |
| `/admin/packages/<int:package_id>` | GET | `packages.admin_package_detail_page` | `admin/package_detail.html` | Keep; parity/fallback review pending |
| `/admin/packages/<int:package_id>/edit` | GET | `packages.admin_package_edit_page` | `admin/package_form.html` | Keep; parity/fallback review pending |
| `/admin/packages/new` | GET | `packages.admin_package_create_page` | `admin/package_form.html` | Keep; parity/fallback review pending |
| `/admin/profile` | GET | `admin_pages.staff_profile_page` | `admin/profile.html` | Keep; parity/fallback review pending |
| `/admin/register-shift` | GET | `admin_pages.staff_register_shift_page` | `admin/register_shift.html` | Keep; parity/fallback review pending |
| `/admin/reports` | GET | `admin_pages.reports_page` | `operations/portal.html` | Keep; parity/fallback review pending |
| `/admin/reviews` | GET | `admin_pages.admin_reviews_page` | `admin/reviews.html` | Keep; parity/fallback review pending |
| `/admin/roles` | GET | `admin_pages.admin_roles_page` | `admin/roles.html` | Keep; parity/fallback review pending |
| `/admin/salary` | GET | `admin_pages.admin_salary_page` | `admin/salaries.html` | Keep; parity/fallback review pending |
| `/admin/security` | GET | `staff_security.page` | `operations/portal.html` | Keep; parity/fallback review pending |
| `/admin/services` | GET | `admin_pages.admin_services_page` | `admin/services.html` | Keep; parity/fallback review pending |
| `/admin/shifts` | GET | `admin_pages.admin_shifts_page` | `admin/shifts.html` | Keep; parity/fallback review pending |
| `/admin/skin-service-map` | GET | `admin_pages.admin_skin_service_map_page` | `admin/skin_service_map.html` | Keep; parity/fallback review pending |
| `/admin/staff` | GET | `admin_pages.admin_staff_page` | `admin/staff.html` | Keep; parity/fallback review pending |
| `/appointments/create` | GET | `customer.appointment_create` | `customer/appointment_create.html`, `customer/booking_react.html` | Keep; parity/fallback review pending |
| `/auth/forgot-password` | GET | `customer.forgot_password_page` | `customer/forgot_password.html` | Keep; parity/fallback review pending |
| `/auth/login` | GET | `customer.login_page` | `customer/login.html` | Keep; parity/fallback review pending |
| `/auth/register` | GET | `customer.register_page` | `customer/register.html` | Keep; parity/fallback review pending |
| `/auth/reset-password` | GET | `customer.reset_password_page` | `customer/reset_password.html` | Keep; parity/fallback review pending |
| `/auth/verify-otp` | GET | `customer.verify_otp_page` | `customer/verify_otp.html` | Keep; parity/fallback review pending |
| `/employee` | GET | `operations.portal` | `operations/portal.html` | Keep; parity/fallback review pending |
| `/employee/<path:screen>` | GET | `operations.portal` | `operations/portal.html` | Keep; parity/fallback review pending |
| `/google0835245852bdc722.html` | GET | `customer.google_verification` | Helper/redirect; inspect caller | Keep; parity/fallback review pending |
| `/health/live` | GET | `release.live` | Helper/redirect; inspect caller | Keep; parity/fallback review pending |
| `/health/ready` | GET | `release.ready` | Helper/redirect; inspect caller | Keep; parity/fallback review pending |
| `/packages` | GET | `packages.package_page` | `customer/packages.html` | Keep; parity/fallback review pending |
| `/packages/<int:package_id>` | GET | `packages.package_page` | `customer/packages.html` | Keep; parity/fallback review pending |
| `/privacy` | GET | `customer.privacy` | `customer/privacy.html` | Keep; parity/fallback review pending |
| `/profile` | GET | `customer.profile` | `customer/profile.html` | Keep; parity/fallback review pending |
| `/services` | GET | `customer.services` | `customer/services.html` | Keep; parity/fallback review pending |
| `/services/<int:service_id>` | GET | `customer.service_detail_page` | `customer/service_detail.html` | Keep; parity/fallback review pending |
| `/skin-analysis` | GET | `skin.page` | `customer/skin_analysis.html` | Keep; parity/fallback review pending |
| `/skin-analysis/<int:analysis_id>` | GET | `skin.detail_page` | `customer/skin_analysis.html` | Keep; parity/fallback review pending |
| `/terms` | GET | `customer.terms` | `customer/terms.html` | Keep; parity/fallback review pending |

INV-02 remaining: role/actions/print/export/query/hash parity and supported flag combinations. No additional legacy file has been accepted for removal. Preserve customer Jinja, salary history and PDF templates.

## API

Literal references are evidence, not an exhaustive consumer list. Dynamic URL construction, direct worker/CLI service calls, external provider callbacks and installed firmware need separate review. Guards below are source declarations; record-level checks and MFA still require handler/service review and tests.

| Blueprint | API route count |
|---|---|
| `admin_loyalty` | 16 |
| `admin_review_stats_alias` | 1 |
| `ai` | 6 |
| `analytics_bp` | 7 |
| `appointment` | 9 |
| `appointment_manage` | 19 |
| `auth` | 10 |
| `chat` | 4 |
| `chat_manage` | 3 |
| `crm` | 7 |
| `dashboard_api` | 5 |
| `invoice_manage` | 8 |
| `iot` | 2 |
| `loyalty` | 21 |
| `operations` | 35 |
| `packages` | 24 |
| `payment` | 6 |
| `profile` | 9 |
| `recommendations` | 3 |
| `release` | 3 |
| `review_bp` | 8 |
| `rfid_manage` | 7 |
| `role_manage` | 4 |
| `salary_manage` | 6 |
| `service` | 4 |
| `service_manage` | 5 |
| `shift_manage` | 12 |
| `skin` | 6 |
| `skin_service_map` | 3 |
| `staff` | 2 |
| `staff_manage` | 12 |
| `staff_security` | 2 |

| Method / URL | Endpoint / declared guard | Matching literal references | Decision |
|---|---|---|---|
| GET `/api/admin/all-schedules` | `shift_manage.get_all_schedules`; roles_required('letan', 'staff', 'admin', 'manager') | `app/static/js/admin/register_shifts.js`, `frontend/src/admin/people/MySchedule.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/appointments` | `appointment_manage.create_appointment`; roles_required('admin', 'manager', 'letan') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx`, `frontend/src/admin/booking/BookingDrawer.tsx`, `frontend/src/admin/booking/Customers.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/appointments` | `appointment_manage.get_all_appointments_admin`; roles_required('admin', 'manager', 'letan') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx`, `frontend/src/admin/booking/BookingDrawer.tsx`, `frontend/src/admin/booking/Customers.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/<int:appointment_id>/create-invoice` | `invoice_manage.create_invoice_from_appointment`; roles_required('letan', 'manager', 'admin') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/appointments/<int:malh>` | `appointment_manage.get_appointment_detail`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx`, `frontend/src/admin/booking/ChangeServices.tsx`, `frontend/src/admin/booking/ChangeStaff.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/appointments/<int:malh>` | `appointment_manage.update_appointment`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx`, `frontend/src/admin/booking/ChangeServices.tsx`, `frontend/src/admin/booking/ChangeStaff.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/<int:malh>/assign` | `appointment_manage.assign_staff_to_appointment`; roles_required('admin', 'manager', 'letan') | `frontend/src/admin/booking/ChangeStaff.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/<int:malh>/cancel` | `appointment_manage.cancel_appointment`; roles_required('admin', 'manager', 'letan') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/appointments/<int:malh>/cancel-customer` | `appointment_manage.cancel_my_appointment`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/<int:malh>/check-in` | `appointment_manage.check_in_appointment`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js`, `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/<int:malh>/complete` | `appointment_manage.complete_appointment`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js` | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/<int:malh>/confirm` | `appointment_manage.confirm_appointment`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js` | Keep; contract/consumer review pending |
| PUT `/api/admin/appointments/<int:malh>/services` | `appointment_manage.change_appointment_services`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/ChangeServices.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/book` | `appointment_manage.book_appointment_customer`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/appointments/check-availability` | `appointment_manage.check_appointment_availability`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/appointments/customers/<int:makh>/treatments` | `appointment_manage.booking_treatments`; roles_required('admin', 'manager', 'letan') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/BookingDrawer.tsx`, `frontend/src/admin/booking/ChangeServices.tsx`, `frontend/src/admin/booking/Customers.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/appointments/my-appointments` | `appointment_manage.get_my_appointments`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/appointments/my-schedule` | `appointment_manage.get_my_schedule_by_date_range`; roles_required('staff', 'letan') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/appointments/statistics` | `appointment_manage.get_appointment_statistics`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/Appointments.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/attendance` | `operations.attendance`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/attendance-adjustments` | `operations.pending_adjustments`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/attendance-adjustments/<int:item_id>/decide` | `operations.decide_adjustment`; staff_api(manage=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/admin/attendance-periods` | `operations.attendance_periods`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/attendance-periods/<int:period_id>/lock` | `operations.lock_attendance`; staff_api(manage=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/attendance/<int:session_id>/approve` | `operations.approve_attendance`; staff_api(manage=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/attendance/exceptions` | `operations.attendance_exception`; staff_api(manage=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/attendance/missing` | `operations.missing_attendance`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/attendance/pending` | `operations.attendance`; staff_api(manage=True) | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/bi/export.csv` | `release.export_report`; roles_required('manager') | `frontend/src/Reports.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/bi/report` | `release.report`; roles_required('manager') | `frontend/src/Reports.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/billing/transactions` | `invoice_manage.billing_transactions`; roles_required('letan', 'manager', 'admin') | `app/static/js/admin/invoices.js`, `frontend/src/admin/billing/Invoices.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/billing/transactions/<kind>/<int:record_id>` | `invoice_manage.billing_transaction_detail`; roles_required('letan', 'manager', 'admin') | `app/static/js/admin/invoices.js`, `frontend/src/admin/billing/InvoicePayment.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/admin/branches` | `operations.branches`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/branches/<int:branch_id>/members/<int:staff_id>` | `operations.membership`; staff_api(admin=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/branches/<int:branch_id>/policy` | `operations.policy`; staff_api(admin=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/conversations/<int:maht>/assign` | `chat_manage.assign_conversation`; roles_required('letan', 'manager', 'admin') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| PUT `/api/admin/conversations/<int:maht>/unassign` | `chat_manage.unassign_conversation`; roles_required('letan', 'manager', 'admin') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/conversations/assignees` | `chat_manage.conversation_assignees`; roles_required('letan', 'manager', 'admin') | `frontend/src/admin/care/Chat.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/crm/customers` | `crm.customers`; roles_required('manager', 'letan') | `frontend/src/CRM.tsx`, `frontend/src/session.test.ts` | Keep; contract/consumer review pending |
| GET `/api/admin/crm/customers/<int:customer_id>` | `crm.customer_history`; roles_required('manager', 'letan') | `frontend/src/CRM.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/customers/<int:makh>/rfid-cards` | `rfid_manage.assign_customer_card`; roles_required(*CARD_ROLES) | `frontend/src/admin/booking/RfidCard.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/customers/<int:makh>/rfid-cards` | `rfid_manage.get_customer_cards`; roles_required(*CARD_ROLES) | `frontend/src/admin/booking/RfidCard.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/customers/<int:makh>/rfid-cards/enroll` | `rfid_manage.start_card_enrollment`; roles_required(*CARD_ROLES) | `frontend/src/admin/booking/RfidCard.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/customers/add` | `staff_manage.add_customer`; roles_required('admin', 'manager') | `app/static/js/admin/customers.js`, `frontend/src/admin/booking/Customers.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/customers/add-quick` | `staff_manage.quick_add_customer`; roles_required('letan', 'manager', 'admin') | `app/static/js/admin/customers.js`, `frontend/src/admin/booking/BookingDrawer.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/customers/detail/<int:makh>` | `staff_manage.get_customer_detail`; roles_required('admin', 'manager', 'letan') | `app/static/js/admin/customers.js`, `frontend/src/admin/billing/PackageSales.tsx`, `frontend/src/admin/booking/Customers.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/customers/edit/<int:makh>` | `staff_manage.edit_customer`; roles_required('admin', 'manager') | `app/static/js/admin/customers.js`, `frontend/src/admin/booking/Customers.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/customers/list` | `staff_manage.get_all_customers`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/admin/appointments.js`, `app/static/js/admin/customers.js`, `frontend/src/admin/booking/BookingDrawer.tsx`, `frontend/src/admin/booking/Customers.tsx` | FIX-02/04: missing-RFID fallback; staff own names/services only |
| PATCH `/api/admin/customers/update-status/<int:makh>` | `staff_manage.update_customer_status`; roles_required('admin', 'manager') | `app/static/js/admin/customers.js`, `frontend/src/admin/booking/Customers.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/invoices` | `invoice_manage.get_all_invoices`; roles_required('letan', 'manager', 'admin') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/invoices/<int:invoice_id>` | `invoice_manage.get_invoice_detail`; roles_required('letan', 'manager', 'admin') | `app/static/js/admin/invoice-payment.js`, `frontend/src/admin/billing/InvoicePayment.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/invoices/<int:invoice_id>/generate-qr` | `invoice_manage.generate_payment_qr`; roles_required('letan', 'manager', 'admin') | `frontend/src/admin/billing/InvoicePayment.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/invoices/<int:invoice_id>/record-payment` | `invoice_manage.record_payment`; roles_required('letan', 'manager', 'admin') | `frontend/src/admin/billing/InvoicePayment.tsx` | Keep; contract/consumer review pending |
| DELETE,GET,POST `/api/admin/invoices/<int:record_id>/loyalty` | `loyalty.target_loyalty`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/invoices/<int:record_id>/loyalty/preview` | `loyalty.preview`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/invoices/<int:record_id>/pay-points` | `loyalty.pay_points`; login_required | `frontend/src/admin/billing/InvoicePayment.tsx` | Keep; contract/consumer review pending |
| DELETE,POST `/api/admin/invoices/<int:record_id>/reward` | `loyalty.target_reward`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET,PUT `/api/admin/loyalty/config` | `admin_loyalty.config`; roles_required('admin', 'manager') | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/loyalty/customers` | `admin_loyalty.customers`; roles_required('admin', 'manager') | `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/loyalty/customers/<int:makh>` | `admin_loyalty.customer_detail`; roles_required('admin', 'manager') | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/loyalty/customers/<int:makh>/adjust` | `admin_loyalty.adjust`; roles_required('admin', 'manager') | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/admin/loyalty/customers/<int:makh>/voucher-gifts` | `admin_loyalty.voucher_gifts`; roles_required(*GIFT_DESK_ROLES); observe_failure('staff_gift', 'customer_gifts') | `app/static/js/admin/voucher-gifts.js`, `frontend/src/admin/care/VoucherGifts.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/loyalty/customers/<int:makh>/vouchers` | `admin_loyalty.payment_vouchers`; roles_required('admin', 'manager', 'letan', 'staff') | `app/static/js/loyalty-payment.js`, `frontend/src/admin/billing/InvoicePayment.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/loyalty/gift-templates` | `admin_loyalty.gift_templates`; roles_required(*GIFT_DESK_ROLES) | `app/static/js/admin/voucher-gifts.js`, `frontend/src/admin/care/VoucherGifts.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/loyalty/overview` | `admin_loyalty.overview`; roles_required('admin', 'manager') | `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/loyalty/redemptions` | `admin_loyalty.redemptions`; roles_required(*GIFT_DESK_ROLES) | `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/loyalty/redemptions/<int:redemption_id>/fulfill` | `admin_loyalty.fulfill`; roles_required(*GIFT_DESK_ROLES) | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/admin/loyalty/rewards` | `admin_loyalty.rewards`; roles_required('admin', 'manager') | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx`, `frontend/src/admin/care/WelcomeVoucher.tsx` | Keep; contract/consumer review pending |
| DELETE,GET,PUT `/api/admin/loyalty/rewards/<int:reward_id>` | `admin_loyalty.reward_detail`; roles_required('admin', 'manager') | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| GET,PUT `/api/admin/loyalty/tiers` | `admin_loyalty.tier_policy`; roles_required('admin', 'manager') | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/loyalty/transactions` | `admin_loyalty.transactions`; roles_required('admin', 'manager') | `frontend/src/admin/care/Loyalty.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/loyalty/voucher-gifts/<int:redemption_id>/cancel` | `admin_loyalty.cancel_voucher_gift`; roles_required('admin', 'manager'); observe_failure('gift', 'cancel') | `app/static/js/admin/voucher-gifts.js`, `frontend/src/admin/care/VoucherGifts.tsx` | Keep; contract/consumer review pending |
| GET,PUT `/api/admin/loyalty/welcome-config` | `admin_loyalty.welcome_config`; roles_required('admin', 'manager'); observe_failure('welcome', 'configure') | `app/static/js/admin/loyalty.js`, `frontend/src/admin/care/Loyalty.tsx`, `frontend/src/admin/care/WelcomeVoucher.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/my-schedule-list` | `appointment_manage.get_my_schedule_by_date_range`; roles_required('staff', 'letan') | `app/static/js/admin/my_schedule.js`, `app/static/js/admin/profile.js`, `app/static/js/admin/register_shifts.js`, `frontend/src/admin/people/MySchedule.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/my-schedule-list` | `shift_manage.get_my_schedule_list`; roles_required('letan', 'staff', 'manager', 'admin') | `app/static/js/admin/my_schedule.js`, `app/static/js/admin/profile.js`, `app/static/js/admin/register_shifts.js`, `frontend/src/admin/people/MySchedule.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/operations/audit` | `operations.audit_log`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/operations/summary` | `operations.summary`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/admin/package-sales` | `packages.counter_sales`; package_sales_required | `app/static/js/admin/package-sales.js`, `frontend/src/admin/billing/PackageSales.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/package-sales/<int:purchase_id>` | `packages.counter_sale_detail`; package_sales_required | `app/static/js/admin/invoices.js`, `app/static/js/admin/package-sales.js`, `frontend/src/admin/billing/PackagePayment.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/package-sales/<int:purchase_id>/status` | `packages.counter_sale_detail`; package_sales_required | `app/static/js/packages.js`, `frontend/src/admin/billing/PackagePayment.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/package-sales/customers` | `packages.sale_customers`; package_sales_required | `app/static/js/admin/package-sales.js`, `frontend/src/admin/billing/PackageSales.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/package-sales/packages` | `packages.counter_sale_packages`; package_sales_required | `app/static/js/admin/package-sales.js`, `frontend/src/admin/billing/PackageSales.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/admin/packages` | `packages.admin_packages`; package_manager_required | `app/static/js/admin/packages.js`, `app/static/js/packages.js`, `frontend/src/admin/catalog/PackageForm.tsx`, `frontend/src/admin/catalog/Packages.tsx` | Keep; contract/consumer review pending |
| GET,PUT `/api/admin/packages/<int:package_id>` | `packages.update_package`; package_manager_required | `app/static/js/admin/packages.js`, `app/static/js/packages.js`, `frontend/src/admin/catalog/PackageForm.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/packages/<int:package_id>/image` | `packages.package_image_upload`; package_manager_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/packages/purchases` | `packages.admin_purchases`; package_manager_required | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| POST `/api/admin/packages/purchases/<int:purchase_id>/confirm-payment` | `packages.confirm_cash`; package_sales_required | `app/static/js/admin/invoices.js`, `app/static/js/admin/package-sales.js`, `app/static/js/packages.js`, `frontend/src/admin/billing/PackagePayment.tsx` | Keep; contract/consumer review pending |
| DELETE,GET,POST `/api/admin/packages/purchases/<int:record_id>/loyalty` | `loyalty.target_loyalty`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/packages/purchases/<int:record_id>/loyalty/preview` | `loyalty.preview`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/packages/purchases/<int:record_id>/pay-points` | `loyalty.pay_points`; login_required | `frontend/src/admin/billing/PackagePayment.tsx` | Keep; contract/consumer review pending |
| DELETE,POST `/api/admin/packages/purchases/<int:record_id>/reward` | `loyalty.target_reward`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| PUT `/api/admin/packages/services/<int:service_id>/post-care` | `packages.edit_post_care`; package_manager_required | `app/static/js/packages.js` | API-03 deprecation candidate; not removed |
| GET `/api/admin/packages/treatments` | `packages.admin_treatments`; treatment_staff_required | `app/static/js/admin/packages.js`, `app/static/js/packages.js`, `frontend/src/admin/catalog/Packages.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/packages/treatments/<int:record_id>` | `packages.admin_treatment_detail`; treatment_staff_required | `app/static/js/admin/packages.js`, `frontend/src/admin/catalog/Packages.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/packages/treatments/<int:record_id>/gifts` | `packages.grant_treatment_gift`; treatment_staff_required | `app/static/js/admin/packages.js`, `frontend/src/admin/catalog/Packages.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/payment-webhook` | `invoice_manage.momo_webhook`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/payroll-lines/<int:line_id>/adjust` | `operations.payroll_adjust`; staff_api(manage=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/admin/payroll-periods` | `operations.payroll_periods`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/payroll-periods/<int:period_id>` | `operations.payroll_detail`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/payroll-periods/<int:period_id>/approve` | `operations.payroll_transition`; staff_api(manage=True); step_up_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/payroll-periods/<int:period_id>/export.csv` | `operations.payroll_export`; staff_api(manage=True); step_up_required | `frontend/src/api.ts` | Keep; contract/consumer review pending |
| POST `/api/admin/payroll-periods/<int:period_id>/lock` | `operations.payroll_transition`; staff_api(manage=True); step_up_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/admin/payroll-periods/<int:period_id>/reconcile` | `operations.reconcile_payroll`; staff_api(manage=True); step_up_required | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/recommendations/baseline` | `crm.baseline`; roles_required('manager') | `frontend/src/CRM.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/reviews/stats` | `admin_review_stats_alias`; roles_required('admin', 'manager') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| PATCH `/api/admin/rfid-cards/<int:card_id>` | `rfid_manage.update_card_status`; roles_required(*CARD_ROLES) | `frontend/src/admin/booking/RfidCard.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/rfid/devices` | `rfid_manage.list_devices`; roles_required(*CARD_ROLES) | `frontend/src/admin/booking/RfidCard.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/rfid/enrollments/<int:enrollment_id>` | `rfid_manage.get_card_enrollment`; roles_required(*CARD_ROLES) | `frontend/src/admin/booking/RfidCard.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/rfid/enrollments/<int:enrollment_id>/cancel` | `rfid_manage.cancel_card_enrollment`; roles_required(*CARD_ROLES) | `frontend/src/admin/booking/RfidCard.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/roles` | `role_manage.create_role`; roles_required('admin'); step_up_required | `app/static/js/admin/roles.js`, `app/static/js/admin/staff.js`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/roles` | `role_manage.get_roles`; roles_required('admin') | `app/static/js/admin/roles.js`, `app/static/js/admin/staff.js`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| DELETE `/api/admin/roles/<int:macv>` | `role_manage.delete_role`; roles_required('admin'); step_up_required | `app/static/js/admin/roles.js`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/roles/<int:macv>` | `role_manage.update_role`; roles_required('admin'); step_up_required | `app/static/js/admin/roles.js`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/runtime/status` | `release.runtime_status`; roles_required('admin') | `frontend/src/Reports.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/salaries` | `salary_manage.get_all_salaries`; roles_required('admin', 'manager') | `app/static/js/admin/salaries.js`, `frontend/src/admin/people/LegacySalary.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/salaries/<int:maluong>` | `salary_manage.adjust_monthly_salary`; roles_required('admin', 'manager'); step_up_required | `app/static/js/admin/salaries.js` | Keep; contract/consumer review pending |
| GET `/api/admin/salaries/<int:maluong>/commissions` | `salary_manage.get_salary_commissions`; roles_required('admin', 'manager') | `app/static/js/admin/salaries.js`, `frontend/src/admin/people/LegacySalary.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/salaries/calculate` | `salary_manage.calculate_salaries`; roles_required('admin', 'manager'); step_up_required | `app/static/js/admin/salaries.js` | Keep; contract/consumer review pending |
| PUT `/api/admin/salaries/daily/<int:id_chitiet>` | `salary_manage.adjust_daily_salary`; roles_required('admin', 'manager'); step_up_required | `app/static/js/admin/salaries.js` | Keep; contract/consumer review pending |
| GET `/api/admin/salaries/export-pdf` | `salary_manage.export_salaries_pdf`; roles_required('admin', 'manager'); step_up_required | `app/static/js/admin/salaries.js`, `frontend/src/admin/people/LegacySalary.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/service-categories` | `service_manage.service_categories`; roles_required('admin', 'manager') | `app/static/js/admin/services.js`, `frontend/src/admin/catalog/Services.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/services` | `service_manage.create_service`; roles_required('admin', 'manager') | `app/static/js/admin/appointments.js`, `app/static/js/admin/services.js`, `frontend/src/admin/booking/Appointments.tsx`, `frontend/src/admin/catalog/Services.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/services` | `service_manage.get_services_admin`; roles_required('admin', 'manager', 'staff', 'letan') | `app/static/js/admin/appointments.js`, `app/static/js/admin/services.js`, `frontend/src/admin/booking/Appointments.tsx`, `frontend/src/admin/catalog/Services.tsx` | Keep; contract/consumer review pending |
| DELETE `/api/admin/services/<int:madv>` | `service_manage.delete_service`; roles_required('admin', 'manager') | `app/static/js/admin/services.js`, `frontend/src/admin/catalog/Services.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/services/<int:madv>` | `service_manage.update_service`; roles_required('admin', 'manager') | `app/static/js/admin/services.js`, `frontend/src/admin/catalog/Services.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/shifts` | `shift_manage.create_shifts`; roles_required('admin', 'manager') | `app/static/js/admin/shifts.js`, `frontend/src/admin/people/Shifts.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/shifts` | `shift_manage.get_shifts`; roles_required('admin', 'manager') | `app/static/js/admin/shifts.js`, `frontend/src/admin/people/Shifts.tsx` | Keep; contract/consumer review pending |
| DELETE `/api/admin/shifts/<int:maca>` | `shift_manage.delete_shift`; roles_required('admin', 'manager') | `app/static/js/admin/shifts.js`, `frontend/src/admin/people/Shifts.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/shifts/<int:maca>` | `shift_manage.update_shift`; roles_required('admin', 'manager') | `app/static/js/admin/shifts.js`, `frontend/src/admin/people/Shifts.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/shifts/<int:shift_id>/branch` | `operations.shift_branch`; staff_api(manage=True) | `frontend/src/Manager.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/shifts/assign` | `shift_manage.assign_staff_to_shift`; roles_required('admin', 'manager') | `app/static/js/admin/shifts.js`, `frontend/src/admin/people/Shifts.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/shifts/register` | `shift_manage.register_for_shift`; roles_required('letan', 'staff', 'manager', 'admin') | `app/static/js/admin/register_shifts.js`, `frontend/src/admin/people/MySchedule.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/shifts/registrations/<int:reg_id>/approve` | `shift_manage.approve_shift_registration`; roles_required('admin', 'manager') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| PUT `/api/admin/shifts/registrations/<int:reg_id>/reject` | `shift_manage.reject_shift_registration`; roles_required('admin', 'manager') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/admin/shifts/registrations/pending` | `shift_manage.get_pending_registrations`; roles_required('admin', 'manager') | `app/static/js/admin/approve_shifts.js`, `frontend/src/admin/people/Shifts.tsx` | Keep; contract/consumer review pending |
| DELETE `/api/admin/shifts/unassign` | `shift_manage.unassign_staff_from_shift`; roles_required('admin', 'manager') | `app/static/js/admin/shifts.js`, `frontend/src/admin/people/Shifts.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/skin-service-map` | `skin_service_map.get_map`; roles_required('admin', 'manager') | `app/static/js/admin/skin-service-map.js`, `frontend/src/admin/care/SkinServiceMap.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/skin-service-map` | `skin_service_map.save_map`; roles_required('admin', 'manager') | `app/static/js/admin/skin-service-map.js`, `frontend/src/admin/care/SkinServiceMap.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/skin-service-map/proposal` | `skin_service_map.proposal`; roles_required('admin', 'manager') | `frontend/src/admin/care/SkinServiceMap.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/staff` | `staff_manage.get_staff_for_booking`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| DELETE `/api/admin/staff/<int:manv>` | `staff_manage.deactivate_staff`; roles_required('admin'); step_up_required | `app/static/js/admin/staff.js`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| PUT `/api/admin/staff/<int:manv>` | `staff_manage.update_staff`; roles_required('admin'); step_up_required | `app/static/js/admin/staff.js`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| POST `/api/admin/staff/add` | `staff_manage.add_staff`; roles_required('admin'); step_up_required | `app/static/js/admin/staff.js`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/staff/available` | `appointment_manage.get_available_staff_for_appointment`; roles_required('admin', 'manager', 'letan') | `app/static/js/admin/appointments.js`, `frontend/src/admin/booking/BookingDrawer.tsx`, `frontend/src/admin/booking/ChangeStaff.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/staff/list-all` | `staff_manage.get_all_staff`; roles_required('admin', 'manager') | `app/static/js/admin/shifts.js`, `app/static/js/admin/staff.js`, `frontend/src/admin/people/Shifts.tsx`, `frontend/src/admin/people/Staff.tsx` | Keep; contract/consumer review pending |
| GET `/api/admin/staff/list-public` | `staff_manage.get_public_staff_list`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/ai/booking/confirm` | `ai.ai_booking_confirm`; customer_required | `app/static/js/ai_chat.js` | Keep; contract/consumer review pending |
| POST `/api/ai/business-summary` | `ai.ai_business_summary`; roles_required('admin', 'manager') | `app/static/js/admin/dashboard.js`, `frontend/src/admin/care/DashboardDetails.tsx` | Keep; contract/consumer review pending |
| POST `/api/ai/chat` | `ai.ai_chat`; See before_request/handler | `app/static/js/ai_chat.js` | Keep; contract/consumer review pending |
| POST `/api/ai/chat/jobs` | `ai.submit_chat_job`; See before_request/handler | `app/static/js/ai_chat.js` | Keep; contract/consumer review pending |
| GET `/api/ai/chat/jobs/<request_id>` | `ai.get_chat_job`; See before_request/handler | `app/static/js/ai_chat.js` | Keep; contract/consumer review pending |
| GET `/api/ai/status` | `ai.ai_status`; See before_request/handler | `app/static/js/admin/dashboard.js`, `app/static/js/ai_chat.js`, `frontend/src/admin/care/DashboardDetails.tsx` | Keep; contract/consumer review pending |
| GET `/api/analytics/appointment-stats` | `analytics_bp.get_appointment_stats`; roles_required('admin', 'manager', 'letan') | `frontend/src/admin/care/DashboardDetails.tsx` | Keep; contract/consumer review pending |
| GET `/api/analytics/average-invoice` | `analytics_bp.get_average_invoice`; roles_required('admin', 'manager') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/analytics/kpi-cards` | `analytics_bp.get_kpi_cards`; roles_required('admin', 'manager') | `frontend/src/admin/care/DashboardDetails.tsx` | Keep; contract/consumer review pending |
| GET `/api/analytics/new-customers` | `analytics_bp.get_new_customers`; roles_required('admin', 'manager') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/analytics/revenue-timeseries` | `analytics_bp.get_revenue_timeseries`; roles_required('admin', 'manager') | `frontend/src/BusinessDashboard.tsx`, `frontend/src/admin/care/DashboardDetails.tsx` | Keep; contract/consumer review pending |
| GET `/api/analytics/summary` | `analytics_bp.get_summary`; roles_required('admin', 'manager') | `frontend/src/BusinessDashboard.tsx`, `frontend/src/admin/care/DashboardDetails.tsx` | Keep; contract/consumer review pending |
| GET `/api/analytics/top-services` | `analytics_bp.get_top_services`; roles_required('admin', 'manager', 'letan') | `frontend/src/admin/care/DashboardDetails.tsx` | Keep; contract/consumer review pending |
| POST,PUT `/api/appointments/<int:malh>/cancel` | `appointment.cancel_my_appointment`; jwt_required() | `app/static/js/customers/profile.js` | Keep; contract/consumer review pending |
| POST `/api/appointments/<int:malh>/complete` | `appointment.complete_appointment_compat`; jwt_required(optional=True) | `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| POST `/api/appointments/<int:malh>/confirm` | `appointment.confirm_appointment_compat`; jwt_required(optional=True) | `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| PUT `/api/appointments/<int:malh>/services` | `appointment.change_my_appointment_services`; jwt_required() | `app/static/js/customers/profile.js` | Keep; contract/consumer review pending |
| GET `/api/appointments/available-slots` | `appointment.get_available_slots`; See before_request/handler | `app/static/js/customers/appointments.js`, `frontend/src/customer/Booking.tsx` | Keep; contract/consumer review pending |
| POST `/api/appointments/available-staff` | `appointment.get_available_staff`; jwt_required(optional=True) | `app/static/js/customers/appointments.js`, `frontend/src/customer/Booking.tsx` | Keep; contract/consumer review pending |
| POST `/api/appointments/check-availability` | `appointment.api_check_staff_availability`; jwt_required(optional=True) | `app/static/js/customers/appointments.js` | Keep; contract/consumer review pending |
| POST `/api/appointments/create` | `appointment.create_appointment`; customer_required | `app/static/js/customers/appointments.js`, `frontend/src/customer/Booking.tsx`, `frontend/src/customer/api.test.ts` | Keep; contract/consumer review pending |
| GET `/api/appointments/my-appointments` | `appointment.get_my_appointments`; jwt_required() | `app/static/js/customers/profile.js`, `frontend/src/customer/Booking.tsx` | Keep; contract/consumer review pending |
| POST `/api/attendance/check-in` | `operations.punch`; staff_api() | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/attendance/check-out` | `operations.punch`; staff_api() | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/auth/forgot-password` | `auth.forgot_password`; See before_request/handler | `app/static/js/customers/auth.js` | Keep; contract/consumer review pending |
| POST `/api/auth/login/customer` | `auth.customer_login`; See before_request/handler | `app/static/js/customers/auth.js` | Keep; contract/consumer review pending |
| POST `/api/auth/login/staff` | `auth.staff_login`; See before_request/handler | `app/static/js/admin/admin_login.js`, `frontend/src/admin/Login.tsx` | Keep; contract/consumer review pending |
| POST `/api/auth/logout` | `auth.logout`; See before_request/handler | `app/static/js/admin/admin_layout.js`, `app/static/js/customers/main.js`, `frontend/src/session.ts` | Keep; contract/consumer review pending |
| GET `/api/auth/profile` | `auth.get_profile`; jwt_required() | `app/static/js/admin/appointments.js` | Keep; contract/consumer review pending |
| POST `/api/auth/register` | `auth.register`; See before_request/handler | `app/static/js/customers/auth.js` | Keep; contract/consumer review pending |
| POST `/api/auth/resend-otp` | `auth.resend_otp`; See before_request/handler | `app/static/js/customers/auth.js` | Keep; contract/consumer review pending |
| POST `/api/auth/reset-password` | `auth.reset_password`; See before_request/handler | `app/static/js/customers/auth.js` | Keep; contract/consumer review pending |
| POST `/api/auth/restore-session` | `auth.restore_customer_session`; See before_request/handler | `app/static/js/customers/auth-session.js` | Keep; contract/consumer review pending |
| POST `/api/auth/verify-otp` | `auth.verify_otp`; See before_request/handler | `app/static/js/customers/auth.js` | Keep; contract/consumer review pending |
| GET `/api/chat/conversations` | `chat.get_my_conversations`; jwt_required() | `app/static/js/admin/chat-unread.js`, `app/static/js/admin/chat.js`, `app/static/js/customers/main.js`, `frontend/src/chat-state.ts` | Keep; contract/consumer review pending |
| POST `/api/chat/conversations` | `chat.start_conversation`; jwt_required() | `app/static/js/admin/chat-unread.js`, `app/static/js/admin/chat.js`, `app/static/js/customers/main.js`, `frontend/src/chat-state.ts` | Keep; contract/consumer review pending |
| GET `/api/chat/conversations/<int:maht>/messages` | `chat.get_conversation_messages`; jwt_required() | `app/static/js/admin/chat.js`, `app/static/js/customers/main.js`, `frontend/src/admin/care/Chat.tsx` | Keep; contract/consumer review pending |
| POST `/api/chat/conversations/<int:maht>/messages` | `chat.send_message`; jwt_required() | `app/static/js/admin/chat.js`, `app/static/js/customers/main.js`, `frontend/src/admin/care/Chat.tsx` | Keep; contract/consumer review pending |
| GET `/api/dashboard/appointments/my-schedule-today` | `dashboard_api.get_my_schedule_today`; roles_required('staff', 'letan') | `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| GET `/api/dashboard/appointments/today` | `dashboard_api.get_today_appointments`; roles_required('admin', 'manager', 'letan') | `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| GET `/api/dashboard/letan-stats` | `dashboard_api.get_letan_stats`; roles_required('letan') | `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| GET `/api/dashboard/staff-stats` | `dashboard_api.get_staff_stats`; roles_required('staff') | `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| GET `/api/dashboard/stats` | `dashboard_api.get_dashboard_stats`; roles_required('admin', 'manager') | `app/static/js/admin/dashboard.js` | Keep; contract/consumer review pending |
| POST `/api/iot/checkin` | `iot.rfid_checkin`; See before_request/handler | `iot/esp32_rfid_checkin/src/main.cpp` | Keep; contract/consumer review pending |
| GET `/api/iot/ping` | `iot.ping`; See before_request/handler | `iot/esp32_rfid_checkin/src/main.cpp` | Keep; contract/consumer review pending |
| GET `/api/loyalty/me` | `loyalty.me`; customer_required | `app/static/js/customers/loyalty.js` | Keep; contract/consumer review pending |
| GET `/api/loyalty/me/transactions` | `loyalty.transactions`; customer_required | `app/static/js/customers/loyalty.js` | Keep; contract/consumer review pending |
| GET `/api/loyalty/my-rewards` | `loyalty.my_rewards`; customer_required | `app/static/js/customers/loyalty.js`, `app/static/js/loyalty-payment.js` | Keep; contract/consumer review pending |
| GET `/api/loyalty/rewards` | `loyalty.rewards`; customer_required | `app/static/js/customers/loyalty.js` | Keep; contract/consumer review pending |
| POST `/api/loyalty/rewards/<int:reward_id>/redeem` | `loyalty.redeem`; customer_required | `app/static/js/customers/loyalty.js` | Keep; contract/consumer review pending |
| GET `/api/me/appointments` | `operations.employee_appointments`; staff_api() | `frontend/src/Appointments.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/attendance` | `operations.history`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET,POST `/api/me/attendance-adjustments` | `operations.adjustments`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/attendance-events` | `operations.my_events`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/commissions` | `operations.commissions`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/communication-preferences` | `crm.get_preferences`; customer_required | `app/static/js/customers/communication-preferences.js` | Keep; contract/consumer review pending |
| PUT `/api/me/communication-preferences` | `crm.put_preferences`; customer_required | `app/static/js/customers/communication-preferences.js` | Keep; contract/consumer review pending |
| GET `/api/me/income-summary` | `operations.income_summary`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/operations` | `operations.me`; staff_api() | `frontend/src/main.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/payslips` | `operations.payslips`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/payslips/<int:line_id>` | `operations.payslip`; staff_api() | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/me/security` | `staff_security.status`; login_required | `frontend/src/Security.tsx`, `frontend/src/StepUpGate.tsx`, `frontend/src/api.ts` | Keep; contract/consumer review pending |
| POST `/api/me/security/<action>` | `staff_security.change`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/me/shifts` | `operations.shifts`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET `/api/me/shifts/today` | `operations.shifts`; staff_api() | `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| POST `/api/me/skin-analyses` | `skin.create`; customer_required | `app/static/js/customers/skin-analysis.js` | Keep; contract/consumer review pending |
| GET `/api/me/skin-analyses` | `skin.list_analyses`; customer_required | `app/static/js/customers/skin-analysis.js` | Keep; contract/consumer review pending |
| GET `/api/me/skin-analyses/<int:analysis_id>` | `skin.detail`; customer_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| DELETE `/api/me/skin-analyses/<int:analysis_id>` | `skin.remove`; customer_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/me/skin-analyses/<int:analysis_id>/image` | `skin.image`; customer_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/me/skin-analyses/<int:analysis_id>/recommendations` | `skin.recommendations`; customer_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/packages` | `packages.packages`; See before_request/handler | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| GET `/api/packages/<int:package_id>` | `packages.package_detail`; See before_request/handler | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| POST `/api/packages/<int:package_id>/purchase` | `packages.purchase_package`; customer_required | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| GET `/api/packages/my-purchases` | `packages.my_purchases`; customer_required | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| GET `/api/packages/my-treatments` | `packages.treatments`; customer_required | `app/static/js/customers/profile.js`, `app/static/js/packages.js`, `frontend/src/customer/Booking.tsx` | Keep; contract/consumer review pending |
| GET `/api/packages/my-treatments/<int:record_id>` | `packages.treatment_detail`; customer_required | `app/static/js/customers/appointments.js`, `app/static/js/packages.js` | Keep; contract/consumer review pending |
| GET `/api/packages/payment-options` | `packages.payment_options`; See before_request/handler | `app/static/js/admin/package-sales.js`, `app/static/js/customers/appointments.js`, `app/static/js/packages.js`, `frontend/src/admin/billing/PackageSales.tsx`, `frontend/src/customer/Booking.tsx` | Keep; contract/consumer review pending |
| GET `/api/packages/purchases/<int:purchase_id>` | `packages.purchase_status`; customer_required | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| POST `/api/packages/purchases/<int:purchase_id>/cancel` | `packages.cancel_purchase`; customer_required | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| GET `/api/packages/purchases/<int:purchase_id>/status` | `packages.purchase_status`; customer_required | `app/static/js/packages.js` | Keep; contract/consumer review pending |
| DELETE,GET,POST `/api/packages/purchases/<int:record_id>/loyalty` | `loyalty.target_loyalty`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/packages/purchases/<int:record_id>/loyalty/preview` | `loyalty.preview`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/packages/purchases/<int:record_id>/pay-points` | `loyalty.pay_points`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| DELETE,POST `/api/packages/purchases/<int:record_id>/reward` | `loyalty.target_reward`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/payment/invoices` | `payment.get_my_invoices`; customer_required | `app/static/js/customers/profile.js` | Keep; contract/consumer review pending |
| GET `/api/payment/invoices/<int:invoice_id>` | `payment.get_my_invoice_details`; customer_required | `app/static/js/customers/profile.js`, `app/static/js/loyalty-payment.js`, `frontend/src/customer/account-panels.tsx` | Keep; contract/consumer review pending |
| POST `/api/payment/invoices/<int:invoice_id>/generate-qr` | `payment.generate_customer_payment_qr`; customer_required | `app/static/js/customers/profile.js` | Keep; contract/consumer review pending |
| POST `/api/payment/invoices/<int:invoice_id>/pay-online` | `payment.pay_for_invoice_online`; customer_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| DELETE,GET,POST `/api/payment/invoices/<int:record_id>/loyalty` | `loyalty.target_loyalty`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/payment/invoices/<int:record_id>/loyalty/preview` | `loyalty.preview`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/payment/invoices/<int:record_id>/pay-points` | `loyalty.pay_points`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| DELETE,POST `/api/payment/invoices/<int:record_id>/reward` | `loyalty.target_reward`; login_required | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/payment/webhook/momo` | `payment.momo_payment_webhook`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/payment/webhook/sepay` | `payment.sepay_payment_webhook`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/profile` | `profile.get_my_profile`; jwt_required() | `app/static/js/admin/profile.js`, `app/static/js/customers/main.js`, `app/static/js/customers/profile.js`, `frontend/src/admin/Profile.tsx`, `frontend/src/customer/api.test.ts` | Keep; contract/consumer review pending |
| GET `/api/profile/appointments/<int:malh>/post-care` | `profile.get_appointment_post_care`; jwt_required() | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/profile/avatar/<path:filename>` | `profile.get_avatar`; See before_request/handler | `app/static/js/admin/chat.js`, `app/static/js/admin/customers.js`, `app/static/js/admin/profile.js`, `app/static/js/admin/staff.js`, `app/static/js/customers/appointments.js`, `app/static/js/customers/main.js`, `app/static/js/customers/profile.js`, `frontend/src/admin/Profile.tsx`, `frontend/src/admin/booking/Customers.tsx`, `frontend/src/admin/people/model.ts` | Keep; contract/consumer review pending |
| PUT `/api/profile/change-password` | `profile.change_password`; jwt_required() | `app/static/js/admin/profile.js`, `app/static/js/customers/profile.js`, `frontend/src/admin/Profile.tsx`, `frontend/src/api.ts`, `frontend/src/customer/account-panels.tsx`, `frontend/src/session.test.ts` | Keep; contract/consumer review pending |
| GET `/api/profile/my-salary` | `profile.get_my_salary_history`; jwt_required(); roles_required('staff', 'letan', 'manager', 'admin') | `app/static/js/admin/my_salary.js`, `frontend/src/Employee.tsx` | Keep; contract/consumer review pending |
| GET `/api/profile/my-schedule` | `profile.get_my_schedule`; jwt_required(); roles_required('staff', 'letan', 'manager', 'admin') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/profile/my-schedule-with-colleagues` | `profile.get_my_schedule_with_colleagues`; jwt_required(); roles_required('staff', 'letan', 'manager', 'admin') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| PUT `/api/profile/update` | `profile.update_my_profile`; jwt_required() | `app/static/js/admin/profile.js`, `app/static/js/customers/profile.js`, `frontend/src/admin/Profile.tsx`, `frontend/src/customer/account-panels.tsx` | Keep; contract/consumer review pending |
| POST `/api/profile/upload-avatar` | `profile.upload_avatar`; jwt_required() | `app/static/js/admin/profile.js`, `app/static/js/customers/profile.js`, `frontend/src/admin/Profile.tsx`, `frontend/src/customer/api.test.ts`, `frontend/src/session.test.ts` | Keep; contract/consumer review pending |
| GET `/api/recommendations` | `recommendations.recommendations`; measure('home') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| POST `/api/recommendations/events` | `recommendations.events`; customer_required | `app/static/js/customers/recommendations.js` | Keep; contract/consumer review pending |
| POST `/api/recommendations/impressions` | `crm.impressions`; customer_required | `app/static/js/customers/recommendation-metrics.js` | Keep; contract/consumer review pending |
| POST `/api/recommendations/impressions/<impression_id>/click` | `crm.click_impression_route`; customer_required | `app/static/js/customers/recommendation-metrics.js` | Keep; contract/consumer review pending |
| GET `/api/recommendations/related/<int:service_id>` | `recommendations.related`; measure('related') | `app/static/js/customers/recommendations.js` | Keep; contract/consumer review pending |
| POST `/api/reviews` | `review_bp.create_review_api`; jwt_required() | `app/static/js/reviews.js` | Keep; contract/consumer review pending |
| DELETE,PUT `/api/reviews/<int:review_id>` | `review_bp.customer_review`; jwt_required() | `app/static/js/reviews.js` | Keep; contract/consumer review pending |
| DELETE,POST,PUT `/api/reviews/<int:review_id>/reply` | `review_bp.official_reply`; roles_required('admin', 'manager', 'staff') | `app/static/js/reviews.js`, `frontend/src/admin/care/Reviews.tsx` | Keep; contract/consumer review pending |
| GET `/api/reviews/admin/stats` | `review_bp.get_admin_review_stats_api`; roles_required('admin', 'manager') | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/reviews/appointments/<int:appointment_id>/context` | `review_bp.review_context`; jwt_required() | `app/static/js/reviews.js` | Keep; contract/consumer review pending |
| GET `/api/reviews/manage` | `review_bp.manage_reviews_api`; roles_required('admin', 'manager', 'staff') | `app/static/js/reviews.js`, `frontend/src/admin/care/Reviews.tsx` | Keep; contract/consumer review pending |
| GET `/api/reviews/my` | `review_bp.get_my_reviews_api`; jwt_required() | `app/static/js/reviews.js` | Keep; contract/consumer review pending |
| GET `/api/reviews/staff/<int:manv>` | `review_bp.get_staff_reviews_api`; See before_request/handler | `app/static/js/admin/my_schedule.js`, `frontend/src/admin/people/MySchedule.tsx` | Keep; contract/consumer review pending |
| GET `/api/services` | `service.get_services`; measure('catalog') | `app/static/js/customers/appointments.js`, `app/static/js/customers/main.js`, `app/static/js/customers/profile.js`, `app/static/js/customers/services.js`, `frontend/src/customer/Booking.tsx`, `frontend/src/customer/api.test.ts`, `scripts/verify_catalog_contract_readonly.py` | Keep; contract/consumer review pending |
| GET `/api/services/<int:service_id>` | `service.get_service_details`; See before_request/handler | `app/static/js/customers/service-detail.js` | Keep; contract/consumer review pending |
| GET `/api/services/<int:service_id>/reviews` | `service.service_reviews`; See before_request/handler | `app/static/js/reviews.js` | Keep; contract/consumer review pending |
| GET `/api/services/categories` | `service.public_categories`; See before_request/handler | `app/static/js/customers/main.js`, `app/static/js/customers/services.js`, `scripts/verify_catalog_contract_readonly.py` | Keep; contract/consumer review pending |
| GET `/api/staff` | `staff.get_all_staff`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |
| GET `/api/staff/<int:manv>` | `staff.get_staff_detail`; See before_request/handler | Check dynamic/non-UI consumers | Keep; contract/consumer review pending |

INV-03 remaining: dynamic/external consumers, compatibility confirm/complete and post-care routes, >200 pagination, and the pending technician-treatment access decision. A registry entry does not prove a contract was accepted.

## Schema

These are desired model structures, not a claim that the configured DB already has the new column. A separate enforced READ ONLY inspection observed PostgreSQL revision **20261104_0027**, **70 tables including alembic_version**, no missing/extra business tables, and one missing model column: `thelieutrinhitem.gift_request_key`. It was not migrated. Evidence: `output/cleanup-v1-2026-11-07/configured-schema-readonly.json`.

| Table | PK | FK targets | Model timestamps: field / representation / default | Decision |
|---|---|---|---|---|
| `ai_booking_draft` | id | khachhang.makh, lichhen.malh, nhanvien.manv | ngaygio: naive/no Python default; created_at: naive/utcnow; expires_at: naive/no Python default; confirmed_at: naive/no Python default | Keep; data/consumer review pending |
| `ai_chat_job` | id | - | created_at: naive/utcnow; started_at: naive/no Python default; completed_at: naive/no Python default; expires_at: naive/no Python default | Keep; data/consumer review pending |
| `appointment_outcome` | malh | lichhen.malh | recorded_at: naive/utcnow | Keep; data/consumer review pending |
| `attendance_adjustment` | id | attendance_session.id, branch.id, calam.maca, nhanvien.manv, nhanvien.manv | proposed_start: aware/no Python default; proposed_end: aware/no Python default; decision_at: aware/no Python default; created_at: aware/utc_now | Keep; data/consumer review pending |
| `attendance_event` | id | branch.id, branch_geo_policy.id, calam.maca, nhanvien.manv | server_at: aware/utc_now | Keep; data/consumer review pending |
| `attendance_period` | id | branch.id, nhanvien.manv | locked_at: aware/no Python default | Keep; data/consumer review pending |
| `attendance_session` | id | attendance_event.id, attendance_event.id, branch.id, branch_geo_policy.id, calam.maca, nhanvien.manv, nhanvien.manv | planned_start: aware/no Python default; planned_end: aware/no Python default; actual_start: aware/no Python default; actual_end: aware/no Python default; approved_at: aware/no Python default | Keep; data/consumer review pending |
| `auth_rate_bucket` | key,bucket | - | expires_at: naive/no Python default | Keep; data/consumer review pending |
| `bangluongchitiet` | id | calam.maca, luong.maluong, nhanvien.manv | - | Keep; data/consumer review pending |
| `branch` | id | - | - | Keep; data/consumer review pending |
| `branch_geo_policy` | id | branch.id, nhanvien.manv | created_at: aware/utc_now | Keep; data/consumer review pending |
| `branch_membership` | branch_id,staff_id | branch.id, nhanvien.manv | - | Keep; data/consumer review pending |
| `calam` | maca | branch.id | - | Keep; data/consumer review pending |
| `chitiethoadon` | macthd | dichvu.madv, hoadon.mahd | - | Keep; data/consumer review pending |
| `chitietlichhen` | malh,madv | dichvu.madv, lichhen.malh | - | Keep; data/consumer review pending |
| `chucvu` | macv | - | - | Keep; data/consumer review pending |
| `commission_entry` | id | dichvu.madv, lichhen.malh, nhanvien.manv | earned_at: naive/no Python default; voided_at: naive/no Python default; created_at: naive/utcnow | Keep; data/consumer review pending |
| `customer_behavior` | id | dichvu.madv, goidichvu.magoi, khachhang.makh | created_at: naive/utcnow | Keep; data/consumer review pending |
| `customer_otp_registration` | makh | khachhang.makh | registered_at: naive/utcnow | Keep; data/consumer review pending |
| `customer_preference` | makh | khachhang.makh | updated_at: naive/utcnow | Keep; data/consumer review pending |
| `customer_preference_audit` | id | khachhang.makh | created_at: naive/utcnow | Keep; data/consumer review pending |
| `customer_rfid_card` | id | khachhang.makh, nhanvien.manv | created_at: naive/utcnow; updated_at: naive/utcnow; revoked_at: naive/no Python default; last_used_at: naive/no Python default | Keep RFID; revision 0027 |
| `dangkyschicht` | id | calam.maca, nhanvien.manv | ngaydangky: naive/utcnow | Keep; data/consumer review pending |
| `danhgia` | madg | khachhang.makh, lichhen.malh, nhanvien.manv | created_at: naive/utcnow; updated_at: naive/no Python default | Keep; data/consumer review pending |
| `danhgiadichvu` | madg,madv | danhgia.madg, dichvu.madv | - | Keep; data/consumer review pending |
| `danhmucdichvu` | id | - | - | Keep; data/consumer review pending |
| `dichvu` | madv | danhmucdichvu.id | - | Keep; data/consumer review pending |
| `goidichvu` | magoi | - | created_at: naive/utcnow; updated_at: naive/utcnow | Keep; data/consumer review pending |
| `goidichvuitem` | id | dichvu.madv, goidichvu.magoi | - | Keep; data/consumer review pending |
| `goidichvupurchase` | id | goidichvu.magoi, khachhang.makh, nhanvien.manv, nhanvien.manv | created_at: naive/utcnow; paid_at: naive/no Python default | Keep; data/consumer review pending |
| `hoadon` | mahd | khachhang.makh, lichhen.malh, nhanvien.manv | ngaylap: naive/utcnow | Keep; data/consumer review pending |
| `hoithoai` | maht | khachhang.makh, nhanvien.manv | ngaybatdau: naive/utcnow; tin_nhan_cuoi_thoi_gian: naive/no Python default | Keep; data/consumer review pending |
| `khachhang` | makh | - | ngaytao: naive/utcnow; resettokenexpire: naive/no Python default; otp_expire: naive/no Python default | Keep; data/consumer review pending |
| `lichhen` | malh | khachhang.makh, nhanvien.manv, nhanvien.manv | ngaygio: naive/no Python default | Keep; data/consumer review pending |
| `lieutrinhusage` | id | dichvu.madv, lichhen.malh, thelieutrinh.mathe, thelieutrinhitem.id | reserved_at: naive/no Python default; consumed_at: naive/no Python default; released_at: naive/no Python default; created_at: naive/utcnow | Keep; data/consumer review pending |
| `loyalty_config` | id | - | - | Keep; data/consumer review pending |
| `loyalty_point_transaction` | id | khachhang.makh, loyalty_wallet.id, nhanvien.manv | created_at: naive/utcnow | Keep; data/consumer review pending |
| `loyalty_redemption_reservation` | id | khachhang.makh | created_at: naive/utcnow; consumed_at: naive/no Python default; released_at: naive/no Python default | Keep; data/consumer review pending |
| `loyalty_reward` | id | - | created_at: naive/utcnow; updated_at: naive/utcnow | Keep; data/consumer review pending |
| `loyalty_reward_redemption` | id | khachhang.makh, loyalty_reward.id, nhanvien.manv, nhanvien.manv, nhanvien.manv | expires_at: naive/no Python default; redeemed_at: naive/utcnow; used_at: naive/no Python default; fulfilled_at: naive/no Python default; cancelled_at: naive/no Python default | Keep; data/consumer review pending |
| `loyalty_wallet` | id | khachhang.makh | created_at: naive/utcnow; updated_at: naive/utcnow | Keep; data/consumer review pending |
| `luong` | maluong | nhanvien.manv | - | Keep; data/consumer review pending |
| `nhanvien` | manv | chucvu.macv | ngaytao: naive/utcnow | Keep; data/consumer review pending |
| `nhanvien_calam` | manv,maca | calam.maca, nhanvien.manv | - | Keep; data/consumer review pending |
| `notificationjob` | id | khachhang.makh, lichhen.malh | scheduled_at: naive/no Python default; sent_at: naive/no Python default; processing_at: naive/no Python default; first_attempt_at: naive/no Python default; created_at: naive/utcnow; updated_at: naive/utcnow | Keep; data/consumer review pending |
| `operations_audit` | id | branch.id, nhanvien.manv | created_at: aware/utc_now | Keep; data/consumer review pending |
| `payment_webhook_event` | id | hoadon.mahd | processed_at: naive/no Python default; created_at: naive/utcnow | Keep; data/consumer review pending |
| `payroll_adjustment` | id | nhanvien.manv, payroll_line.id | created_at: aware/utc_now | Keep; data/consumer review pending |
| `payroll_commission_claim` | commission_id | branch.id, commission_entry.id, payroll_line.id | - | Keep; data/consumer review pending |
| `payroll_commission_delta` | id | commission_entry.id, payroll_line.id | - | Keep; data/consumer review pending |
| `payroll_line` | id | nhanvien.manv, payroll_period.id | - | Keep; data/consumer review pending |
| `payroll_period` | id | attendance_period.id, branch.id, nhanvien.manv, nhanvien.manv | locked_at: aware/no Python default | Keep; data/consumer review pending |
| `recommendation_impression` | id | dichvu.madv, goidichvu.magoi, khachhang.makh | created_at: naive/utcnow; clicked_at: naive/no Python default | Keep; data/consumer review pending |
| `recommendation_timing` | id | - | created_at: naive/utcnow | Keep; data/consumer review pending |
| `report_export_audit` | id | nhanvien.manv | created_at: naive/utcnow | Keep; data/consumer review pending |
| `reviewreply` | id | danhgia.madg, nhanvien.manv | created_at: naive/utcnow; updated_at: naive/no Python default | Keep; data/consumer review pending |
| `rfid_enrollment` | id | customer_rfid_card.id, khachhang.makh, nhanvien.manv | created_at: naive/utcnow; expires_at: naive/no Python default; completed_at: naive/no Python default | Keep RFID; revision 0027 |
| `skin_analysis` | id | khachhang.makh | consent_at: naive/no Python default; created_at: naive/utcnow | Keep; data/consumer review pending |
| `skin_service_map` | id | dichvu.madv, nhanvien.manv | approved_at: naive/utcnow | Keep; data/consumer review pending |
| `staff_mfa` | staff_id | nhanvien.manv | pending_expires_at: naive/no Python default; enabled_at: naive/no Python default | Keep; data/consumer review pending |
| `staff_recovery_code` | code_hash | nhanvien.manv | used_at: naive/no Python default | Keep; data/consumer review pending |
| `staff_security_audit` | id | nhanvien.manv | created_at: naive/utcnow | Keep; data/consumer review pending |
| `staff_step_up` | token_hash | nhanvien.manv | expires_at: naive/no Python default | Keep; data/consumer review pending |
| `thanhtoan` | matt | hoadon.mahd | ngaythanhtoan: naive/utcnow | Keep; data/consumer review pending |
| `thelieutrinh` | mathe | goidichvu.magoi, goidichvupurchase.id, khachhang.makh | purchased_at: naive/no Python default; activated_at: naive/no Python default; expires_at: naive/no Python default; created_at: naive/utcnow; updated_at: naive/utcnow | Keep; data/consumer review pending |
| `thelieutrinhitem` | id | dichvu.madv, nhanvien.manv, thelieutrinh.mathe | valid_from: naive/no Python default; expires_at: naive/no Python default; created_at: naive/utcnow | Keep; 0028 gift key tested only on disposable DB |
| `tinnhan` | matn | hoithoai.maht, khachhang.makh, nhanvien.manv | thoigiangui: naive/utcnow | Keep; data/consumer review pending |
| `welcome_voucher_config` | id | loyalty_reward.id, nhanvien.manv | starts_at: naive/no Python default; ends_at: naive/no Python default; updated_at: naive/utcnow | Keep; data/consumer review pending |
| `worker_heartbeat` | name | - | last_seen_at: naive/no Python default | Keep; data/consumer review pending |

INV-04 update: read-only FK/index/type/nullable inspection is recorded in schema-matrix.md. Eight differences: two approved gift-key additions, a review unique constraint, a review FK CASCADE mismatch (remove/add), a composite appointment index and two missing single-column appointment indexes. No DDL applied. Server-default parity and historical timestamp origins still require review. Naive columns do not necessarily use the same zone. Aware timestamps and JWT/TOTP epoch values represent absolute instants; do not add seven hours blindly.

## Pending findings

- FIX-03: shared explicit clocks and UTC-to-Vietnam financial boundaries/grouping implemented; tested midnight/month/year/leap-day cases. Existing storage/history unchanged; global Vietnam storage cutover remains open.
- FIX-04 decision resolved: technicians read only assigned customers' registered treatments with no contact/gift action. Reception, managers and admins gift services; reception still cannot edit the package catalog. Treatment GET scope and gift guards are updated in code; check the latest acceptance results in progress.md.
- API-01: admin treatment/purchase/counter-sale lists now have cursor pagination beyond 200; bounded SQL status filtering and batched page serialization. React and legacy treatment lists expose load-more/retry and discard stale responses after filter changes. Detail keeps history; list no longer embeds the entire per-treatment history.
- API-03: appointment confirm/complete compatibility writes and old package post-care write are retired with HTTP 410; dashboard uses canonical admin routes. No provider/worker/IoT route removed.
- CLEAN-01: no additional renderer/fallback removal without parity and consumer evidence.
- DB-03: no business table/column accepted for dropping; preserve ledgers, audits, consent and historical payroll.
