export const auditActions: Record<string, string> = {
  policy_created: 'Cập nhật chính sách GPS', adjustment_requested: 'Gửi yêu cầu chỉnh công', attendance_corrected: 'Cập nhật giờ công',
  branch_created: 'Tạo cơ sở', branch_removed: 'Ngừng sử dụng cơ sở', branch_members_added: 'Phân nhân viên vào cơ sở',
  branch_member_set: 'Cập nhật cơ sở của nhân viên', shift_branch_set: 'Gắn ca vào cơ sở', policy_updated: 'Cập nhật chính sách GPS',
  attendance_approve: 'Duyệt công', attendance_reject: 'Không duyệt công', adjustment_approve: 'Duyệt yêu cầu chỉnh công',
  adjustment_reject: 'Từ chối yêu cầu chỉnh công', attendance_exception_absence: 'Xác nhận vắng mặt',
  attendance_exception_manual: 'Ghi nhận giờ công thủ công', attendance_period_created: 'Tạo kỳ công',
  attendance_period_locked: 'Khóa kỳ công', attendance_period_merged: 'Gộp kỳ công', attendance_period_expanded: 'Mở rộng kỳ công',
  payroll_created: 'Tạo bảng lương', payroll_adjusted: 'Điều chỉnh lương', payroll_finalize: 'Chốt bảng lương',
  payroll_reopen: 'Mở lại bảng lương', payroll_approve: 'Duyệt bảng lương', payroll_lock: 'Khóa bảng lương', payroll_commission_reconciled: 'Đối soát hoa hồng',
  payroll_expanded: 'Mở rộng bảng lương cả tháng', payroll_recalculated: 'Tính lại lương tháng',
};
export const auditActionLabel = (action: string) => auditActions[action] || 'Thao tác khác';
