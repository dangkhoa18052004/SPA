/** Old pending appointments belong to the confirmed group; there is no confirmation step. */
export const appointmentStatus = (value: string) => value === 'pending' ? 'confirmed' : value;
export const appointmentStatusLabels: Record<string, string> = {
  confirmed: 'Đã xác nhận', in_progress: 'Đang thực hiện', completed: 'Đã hoàn thành', cancelled: 'Đã hủy',
};
export const appointmentStatusColors: Record<string, string> = {
  confirmed: 'blue', in_progress: 'cyan', completed: 'green', cancelled: 'default',
};
