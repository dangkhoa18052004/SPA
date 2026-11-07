# UI renderers — generated source checkpoint

Run `python scripts/cleanup_inventory.py`. This is a route/template map, not a parity sign-off. Shared layouts/includes and Vite chunks remain runtime dependencies. Use the manual screen/asset matrix in inventory.md before removing a renderer.

| URL | Handler | Renderer family | Literal templates | Decision |
| --- | --- | --- | --- | --- |
| `GET /` | `app/routes/customer_bp.py:25` | Jinja/helper; inspect enhancement flag | `customer/index.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/<path:unknown_path>` | `app/admin/admin_bp.py:124` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/appointments` | `app/admin/admin_bp.py:43` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/approve-shifts` | `app/admin/admin_bp.py:108` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/chat` | `app/admin/admin_bp.py:70` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/crm` | `app/admin/admin_bp.py:17` | React main; incomplete build 503; rollout flags and legacy query retired | `operations/portal.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/customers` | `app/admin/admin_bp.py:86` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/dashboard` | `app/admin/admin_bp.py:38` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/invoices` | `app/admin/admin_bp.py:113` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/login` | `app/admin/admin_bp.py:33` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/loyalty` | `app/admin/loyalty_manage_bp.py:32` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/my-salary` | `app/admin/admin_bp.py:96` | Jinja personal salary or employee redirect | `admin/my_salary.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/my-schedule` | `app/admin/admin_bp.py:91` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/operations` | `app/routes/operations_bp.py:544` | React main; incomplete build 503; rollout flags and legacy query retired | `operations/portal.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/operations/<path:screen>` | `app/routes/operations_bp.py:544` | React main; incomplete build 503; rollout flags and legacy query retired | `operations/portal.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/package-sales` | `app/routes/package_bp.py:105` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/packages` | `app/routes/package_bp.py:144` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/packages/<int:package_id>` | `app/routes/package_bp.py:154` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/packages/<int:package_id>/edit` | `app/routes/package_bp.py:159` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/packages/new` | `app/routes/package_bp.py:149` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/profile` | `app/admin/admin_bp.py:118` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/register-shift` | `app/admin/admin_bp.py:103` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/reports` | `app/admin/admin_bp.py:7` | React main; incomplete build 503; rollout flags and legacy query retired | `operations/portal.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/reviews` | `app/admin/admin_bp.py:27` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/roles` | `app/admin/admin_bp.py:81` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/salary` | `app/admin/admin_bp.py:58` | Jinja salary when GPS payroll off; React history when on | `admin/salaries.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/security` | `app/routes/staff_security_bp.py:40` | React main; incomplete build 503; rollout flags and legacy query retired | `operations/portal.html` | Keep; replacement/fallback must be verified per screen |
| `GET /admin/services` | `app/admin/admin_bp.py:65` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/shifts` | `app/admin/admin_bp.py:53` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/skin-service-map` | `app/admin/admin_bp.py:76` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /admin/staff` | `app/admin/admin_bp.py:48` | React main; incomplete build 503; rollout flags and legacy query retired | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /appointments/create` | `app/routes/customer_bp.py:92` | Jinja/helper; inspect enhancement flag | `customer/appointment_create.html`<br>`customer/booking_react.html` | Keep; replacement/fallback must be verified per screen |
| `GET /auth/forgot-password` | `app/routes/customer_bp.py:84` | Jinja/helper; inspect enhancement flag | `customer/forgot_password.html` | Keep; replacement/fallback must be verified per screen |
| `GET /auth/login` | `app/routes/customer_bp.py:62` | Jinja/helper; inspect enhancement flag | `customer/login.html` | Keep; replacement/fallback must be verified per screen |
| `GET /auth/register` | `app/routes/customer_bp.py:72` | Jinja/helper; inspect enhancement flag | `customer/register.html` | Keep; replacement/fallback must be verified per screen |
| `GET /auth/reset-password` | `app/routes/customer_bp.py:88` | Jinja/helper; inspect enhancement flag | `customer/reset_password.html` | Keep; replacement/fallback must be verified per screen |
| `GET /auth/verify-otp` | `app/routes/customer_bp.py:79` | Jinja/helper; inspect enhancement flag | `customer/verify_otp.html` | Keep; replacement/fallback must be verified per screen |
| `GET /employee` | `app/routes/operations_bp.py:544` | React main | `operations/portal.html` | Keep; replacement/fallback must be verified per screen |
| `GET /employee/<path:screen>` | `app/routes/operations_bp.py:544` | React main | `operations/portal.html` | Keep; replacement/fallback must be verified per screen |
| `GET /google0835245852bdc722.html` | `app/routes/customer_bp.py:30` | Jinja/helper; inspect enhancement flag | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /health/live` | `app/routes/release_bp.py:31` | Jinja/helper; inspect enhancement flag | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /health/ready` | `app/routes/release_bp.py:36` | Jinja/helper; inspect enhancement flag | Helper/redirect/technical resource | Keep; replacement/fallback must be verified per screen |
| `GET /packages` | `app/routes/package_bp.py:136` | Jinja/helper; inspect enhancement flag | `customer/packages.html` | Keep; replacement/fallback must be verified per screen |
| `GET /packages/<int:package_id>` | `app/routes/package_bp.py:136` | Jinja/helper; inspect enhancement flag | `customer/packages.html` | Keep; replacement/fallback must be verified per screen |
| `GET /privacy` | `app/routes/customer_bp.py:43` | Jinja/helper; inspect enhancement flag | `customer/privacy.html` | Keep; replacement/fallback must be verified per screen |
| `GET /profile` | `app/routes/customer_bp.py:104` | Jinja/helper; inspect enhancement flag | `customer/profile.html` | Keep; replacement/fallback must be verified per screen |
| `GET /services` | `app/routes/customer_bp.py:100` | Jinja/helper; inspect enhancement flag | `customer/services.html` | Keep; replacement/fallback must be verified per screen |
| `GET /services/<int:service_id>` | `app/routes/customer_bp.py:48` | Jinja/helper; inspect enhancement flag | `customer/service_detail.html` | Keep; replacement/fallback must be verified per screen |
| `GET /skin-analysis` | `app/routes/skin_bp.py:37` | Jinja/helper; inspect enhancement flag | `customer/skin_analysis.html` | Keep; replacement/fallback must be verified per screen |
| `GET /skin-analysis/<int:analysis_id>` | `app/routes/skin_bp.py:45` | Jinja/helper; inspect enhancement flag | `customer/skin_analysis.html` | Keep; replacement/fallback must be verified per screen |
| `GET /terms` | `app/routes/customer_bp.py:38` | Jinja/helper; inspect enhancement flag | `customer/terms.html` | Keep; replacement/fallback must be verified per screen |
