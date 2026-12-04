import { DatePicker } from 'antd';
import type { InputProps } from 'antd';
import dayjs from 'dayjs';
import 'dayjs/locale/vi';
dayjs.locale('vi');

type Props = Pick<InputProps, 'id' | 'disabled' | 'style' | 'className' | 'aria-label' | 'required'> & {
  value?: string; type?: 'date' | 'month' | 'datetime-local'; min?: string; max?: string;
  onChange?: (event: { target: { value: string } }) => void;
};

/** Display Vietnamese dates while keeping the API/Form value as an ISO date string. */
export default function DateInput({ value, onChange, type = 'date', min, max, ...props }: Props) {
  const month = type === 'month';
  const withTime = type === 'datetime-local';
  const parsed = value ? dayjs(value) : null;
  return <DatePicker {...props} className={`date-input ${props.className || ''}`} picker={month ? 'month' : 'date'}
    value={parsed?.isValid() ? parsed.locale('vi') : null} format={month ? '[Tháng] MM/YYYY' : withTime ? 'DD/MM/YYYY HH:mm' : 'DD/MM/YYYY'}
    showTime={withTime ? { format: 'HH:mm' } : false}
    placeholder={month ? 'Tháng/năm' : withTime ? 'Ngày/tháng/năm giờ:phút' : 'Ngày/tháng/năm'} minDate={min ? dayjs(min) : undefined} maxDate={max ? dayjs(max) : undefined}
    onChange={date => onChange?.({ target: { value: date ? date.format(month ? 'YYYY-MM' : withTime ? 'YYYY-MM-DDTHH:mm' : 'YYYY-MM-DD') : '' } })} />;
}
