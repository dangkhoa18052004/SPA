# Timestamp columns — source checkpoint

Generated from model metadata plus explicitly reviewed business fields. This is not an executable backfill manifest. Defaults do not prove the clock of imported or explicitly assigned rows. See time-cutover.md for ordering and acceptance criteria. JWT NumericDate/TOTP epoch values are not database wall times.

| Column | Type convention | Python default | Current origin / review requirement | Cutover state |
| --- | --- | --- | --- | --- |
| `ai_booking_draft.ngaygio` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `ai_booking_draft.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `ai_booking_draft.expires_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `ai_booking_draft.confirmed_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `ai_chat_job.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `ai_chat_job.started_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `ai_chat_job.completed_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `ai_chat_job.expires_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `appointment_outcome.recorded_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_adjustment.proposed_start` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_adjustment.proposed_end` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_adjustment.decision_at` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_adjustment.created_at` | aware | utc_now | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_event.server_at` | aware | utc_now | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_period.locked_at` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_session.planned_start` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_session.planned_end` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_session.actual_start` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_session.actual_end` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `attendance_session.approved_at` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `auth_rate_bucket.expires_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `branch_geo_policy.created_at` | aware | utc_now | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `commission_entry.earned_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `commission_entry.voided_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `commission_entry.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `customer_behavior.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `customer_otp_registration.registered_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `customer_preference.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `customer_preference_audit.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `customer_rfid_card.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `customer_rfid_card.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `customer_rfid_card.revoked_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `customer_rfid_card.last_used_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `dangkyschicht.ngaydangky` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `danhgia.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `danhgia.updated_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `goidichvu.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `goidichvu.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `goidichvupurchase.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `goidichvupurchase.paid_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `hoadon.ngaylap` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `hoithoai.ngaybatdau` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `hoithoai.tin_nhan_cuoi_thoi_gian` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `khachhang.ngaytao` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `khachhang.resettokenexpire` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `khachhang.otp_expire` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `lichhen.ngaygio` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `lieutrinhusage.reserved_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `lieutrinhusage.consumed_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `lieutrinhusage.released_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `lieutrinhusage.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_point_transaction.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_redemption_reservation.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_redemption_reservation.consumed_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_redemption_reservation.released_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_reward.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_reward.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_reward_redemption.expires_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_reward_redemption.redeemed_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_reward_redemption.used_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_reward_redemption.fulfilled_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_reward_redemption.cancelled_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_wallet.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `loyalty_wallet.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `nhanvien.ngaytao` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `notificationjob.scheduled_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `notificationjob.sent_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `notificationjob.processing_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `notificationjob.first_attempt_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `notificationjob.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `notificationjob.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `operations_audit.created_at` | aware | utc_now | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `payment_webhook_event.processed_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `payment_webhook_event.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `payroll_adjustment.created_at` | aware | utc_now | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `payroll_period.locked_at` | aware | - | Aware absolute instant; format +07, preserve epoch/instant (no +7 data shift) | FIX-03a new-code contract; no historical backfill applied |
| `recommendation_impression.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `recommendation_impression.clicked_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `recommendation_timing.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `report_export_audit.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `reviewreply.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `reviewreply.updated_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `rfid_enrollment.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `rfid_enrollment.expires_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `rfid_enrollment.completed_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `skin_analysis.consent_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `skin_analysis.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `skin_service_map.approved_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `staff_mfa.pending_expires_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `staff_mfa.enabled_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `staff_recovery_code.used_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `staff_security_audit.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `staff_step_up.expires_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `thanhtoan.ngaythanhtoan` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinh.purchased_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinh.activated_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinh.expires_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinh.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinh.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinhitem.valid_from` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinhitem.expires_at` | naive | - | New service writes: VN wall time; preserve imported history pending FIX-03b | FIX-03a new-code contract; no historical backfill applied |
| `thelieutrinhitem.created_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `tinnhan.thoigiangui` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `welcome_voucher_config.starts_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `welcome_voucher_config.ends_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
| `welcome_voucher_config.updated_at` | naive | vn_now | New application writes: VN wall time; historical origin unknown (FIX-03b paused) | FIX-03a new-code contract; no historical backfill applied |
| `worker_heartbeat.last_seen_at` | naive | - | Explicit writer; inspect security/job/business clock and historical origin | FIX-03a new-code contract; no historical backfill applied |
