/* Isolated staff/admin concepts. Synthetic data only; no network or storage writes. */
(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('portal-data').textContent);
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const money = value => new Intl.NumberFormat('vi-VN').format(value) + ' đ';
  const shortMoney = value => new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 }).format(value / 1000000) + ' tr';
  const hours = minutes => new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 }).format(minutes / 60) + ' giờ';
  const dateLabel = value => value.split('-').reverse().join('/');
  const normalize = value => String(value).toLocaleLowerCase('vi').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').trim();
  const addDays = (value, offset) => { const result = new Date(value + 'T12:00:00Z'); result.setUTCDate(result.getUTCDate() + offset); return result.toISOString().slice(0, 10); };
  const sum = (items, key) => items.reduce((total, row) => total + row[key], 0);
  const el = (tag, attrs = {}, ...children) => {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([key, value]) => {
      if (key === 'class') node.className = value;
      else if (key === 'text') node.textContent = value;
      else node.setAttribute(key, String(value));
    });
    children.flat().forEach(child => { if (child !== null && child !== undefined) node.append(child); });
    return node;
  };
  const svg = (name, size = 20) => {
    const node = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    Object.entries({ width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' }).forEach(([key, value]) => node.setAttribute(key, value));
    const use = document.createElementNS(node.namespaceURI, 'use'); use.setAttribute('href', '#i-' + name); node.append(use); return node;
  };
  const labels = {
    pending: 'Chờ xác nhận', confirmed: 'Đã xác nhận', in_progress: 'Đang phục vụ', completed: 'Hoàn tất', cancelled: 'Đã hủy',
    working: 'Đang làm việc', break: 'Tạm nghỉ', off: 'Nghỉ hôm nay',
    approved: 'Đã duyệt', needs_review: 'Cần đối chiếu', locked: 'Đã chốt', draft: 'Chưa chốt',
  };
  const tones = { pending: 'amber', confirmed: 'blue', in_progress: 'purple', completed: 'green', cancelled: 'gray', working: 'green', break: 'amber', off: 'gray', approved: 'green', needs_review: 'red', locked: 'green', draft: 'amber' };
  const statusText = (value, kind) => kind === 'attendance' && value === 'pending' ? 'Chờ duyệt' : labels[value] || value;
  const badge = (value, kind) => el('span', { class: 'badge badge-' + (tones[value] || 'gray'), text: statusText(value, kind) });
  const personName = row => row.staff || row.customer || row.name;
  const cellText = (primary, secondary = '') => el('div', {}, el('span', { class: 'cell-primary', text: primary }), secondary ? el('span', { class: 'cell-secondary', text: secondary }) : null);
  let period = 7;
  let toastTimer;
  const notify = message => {
    $('#live-status').textContent = message;
    $('.toast')?.remove(); clearTimeout(toastTimer);
    const toast = el('div', { class: 'toast', text: message }); document.body.append(toast);
    toastTimer = setTimeout(() => toast.remove(), 5000);
  };

  // Keep the mobile menu keyboard-accessible and out of the tab order when closed.
  const sidebar = $('#sidebar');
  const mobileMenu = matchMedia('(max-width:1099px)');
  const setMenu = open => {
    document.body.classList.toggle('menu-open', open);
    $('#menu-overlay').hidden = !open;
    $('#open-menu').setAttribute('aria-expanded', String(open));
    sidebar.inert = mobileMenu.matches && !open;
    if (open) { sidebar.setAttribute('role', 'dialog'); sidebar.setAttribute('aria-modal', 'true'); $('#close-menu').focus(); }
    else { sidebar.removeAttribute('role'); sidebar.removeAttribute('aria-modal'); }
  };
  $('#open-menu').addEventListener('click', () => setMenu(true));
  const closeMenu = () => { setMenu(false); $('#open-menu').focus(); };
  $('#close-menu').addEventListener('click', closeMenu);
  $('#menu-overlay').addEventListener('click', closeMenu);
  mobileMenu.addEventListener('change', () => setMenu(false));
  setMenu(false);
  document.addEventListener('keydown', event => {
    if (!document.body.classList.contains('menu-open')) return;
    if (event.key === 'Escape') { event.preventDefault(); closeMenu(); }
    if (event.key === 'Tab') {
      const items = $$('a[href],button:not([disabled])', sidebar).filter(node => node.getClientRects().length);
      const first = items[0], last = items.at(-1);
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });

  const kpis = (selector, items) => {
    const root = $(selector); if (!root) return;
    root.replaceChildren(...items.map(([label, value, meta, icon, accent]) => el('article', { class: 'kpi' + (accent ? ' kpi-accent' : '') },
      el('div', { class: 'kpi-top' }, el('h2', { class: 'kpi-label', text: label }), el('span', { class: 'kpi-icon' }, svg(icon))),
      el('strong', { class: 'kpi-value', text: value }), el('p', { class: 'kpi-meta', text: meta }))));
  };
  const counts = () => Object.fromEntries(['pending', 'confirmed', 'in_progress', 'completed', 'cancelled'].map(key => [key, data.appointments.filter(row => row.status === key).length]));
  const updateMetrics = () => {
    const c = counts();
    const income = data.payroll[0];
    const collected = sum(data.appointments.filter(row => row.status === 'completed'), 'price');
    kpis('#dashboard-kpis', [
      ['Đã thu hôm nay', shortMoney(collected) + ' đ', 'Từ các lịch hoàn tất trong mẫu', 'wallet', true],
      ['Lịch hẹn hôm nay', data.appointments.length, `${c.completed} hoàn tất · ${c.cancelled} đã hủy`, 'calendar'],
      ['Đang phục vụ', c.in_progress, 'Các lịch đang được thực hiện', 'leaf'],
      ['Nhân viên trong ca', data.people.filter(row => row.state === 'working').length, `${data.people.length} nhân viên trong danh sách`, 'people'],
    ]);
    const appointmentMetrics = [
      ['Tổng lịch được giao', data.appointments.length, 'Trong ngày mẫu 03/12/2026', 'calendar', true],
      ['Đang phục vụ', c.in_progress, 'Ưu tiên theo dõi tiến độ', 'leaf'],
      ['Sắp phục vụ', c.confirmed, 'Các lịch đã được xác nhận', 'clock'],
      ['Đã hoàn tất', c.completed, 'Đã kết thúc phục vụ', 'check'],
    ];
    if (data.role === 'admin') appointmentMetrics[0] = ['Tổng lịch hẹn', data.appointments.length, 'Trong ngày mẫu 03/12/2026', 'calendar', true];
    kpis('#appointment-kpis', appointmentMetrics);
    kpis('#employee-kpis', [
      ['Lịch khách hôm nay', data.appointments.length, 'Chỉ lịch được phân công cho bạn', 'calendar', true],
      ['Đã hoàn tất', c.completed, 'Trong ngày làm việc mẫu', 'check'],
      ['Đang phục vụ', c.in_progress, 'Xem chi tiết để tiếp tục', 'leaf'],
      ['Sắp đón khách', c.confirmed, 'Đã xác nhận, chưa bắt đầu', 'clock'],
    ]);
    kpis('#staff-kpis', [
      ['Tổng nhân viên', data.people.length, 'Trong danh sách minh họa', 'people', true],
      ['Đang làm việc', data.people.filter(row => row.state === 'working').length, 'Theo trạng thái ca mẫu', 'check'],
      ['Tạm nghỉ', data.people.filter(row => row.state === 'break').length, 'Sẽ tiếp tục trong ca', 'clock'],
      ['Nghỉ hôm nay', data.people.filter(row => row.state === 'off').length, 'Chưa có ca trong ngày mẫu', 'calendar'],
    ]);
    kpis('#attendance-kpis', [
      ['Chờ duyệt', data.attendance.filter(row => row.status === 'pending').length, 'Xem giờ thực tế trước khi duyệt', 'clock', true],
      ['Cần đối chiếu', data.attendance.filter(row => row.status === 'needs_review').length, 'Có thông tin cần kiểm tra', 'search'],
      ['Đã duyệt', data.attendance.filter(row => row.status === 'approved').length, 'Đã được xác nhận trong mẫu', 'check'],
      ['Công đã duyệt', hours(sum(data.attendance.filter(row => row.status === 'approved'), 'minutes')), 'Trong các bản ghi đang hiển thị', 'people'],
    ]);
    kpis('#payroll-kpis', [
      ['Tổng trước thuế/BH', shortMoney(sum(data.payroll, 'net')) + ' đ', 'Gồm cả dòng chưa chốt', 'wallet', true],
      ['Hoa hồng dịch vụ', shortMoney(sum(data.payroll, 'commission')) + ' đ', 'Tách riêng khỏi lương công', 'leaf'],
      ['Phiếu đã chốt', data.payroll.filter(row => row.status === 'locked').length, 'Kỳ tháng 11/2026', 'check'],
      ['Phiếu chưa chốt', data.payroll.filter(row => row.status === 'draft').length, 'Chưa phải số tiền thanh toán', 'clock'],
    ]);
    kpis('#income-kpis', [
      ['Tổng dự kiến', shortMoney(income.net) + ' đ', 'Trước thuế/bảo hiểm · Chưa chốt', 'wallet', true],
      ['Giờ công trong kỳ', income.hours + ' giờ', 'Kỳ lương tháng 11/2026', 'clock'],
      ['Hoa hồng', money(income.commission), 'Dịch vụ trong kỳ mẫu', 'leaf'],
      ['Trạng thái phiếu', labels[income.status], 'Chưa phải xác nhận thanh toán', 'check'],
    ]);
    if (data.role === 'admin' && data.revenue.length) data.revenue.at(-1).value = collected;
    const attention = $('#attention-items');
    if (attention) {
      const todo = [
        ['Lịch chờ xác nhận', c.pending, 'Kiểm tra trước khi đón khách', '/preview/ui/admin/appointments?status=pending'],
        ['Công cần đối chiếu', data.attendance.filter(row => row.status === 'needs_review').length, 'Giờ vào/ra cần kiểm tra', '/preview/ui/admin/attendance?status=needs_review'],
        ['Phiếu lương chưa chốt', data.payroll.filter(row => row.status === 'draft').length, 'Rà soát từng khoản trong kỳ', '/preview/ui/admin/payroll?status=draft'],
      ];
      attention.replaceChildren(...todo.map(([label, value, note, href]) => el('a', { class: 'attention-item', href }, el('span', {}, el('span', { text: label }), el('small', { text: note })), el('strong', { text: value }))));
    }
    const flow = $('#flow-stages');
    if (flow) flow.replaceChildren(...['pending', 'confirmed', 'in_progress', 'completed'].map((key, index) => el('div', { class: 'flow-stage' }, el('span', { class: 'flow-node', text: index + 1 }), el('span', { text: labels[key] }), el('strong', { text: c[key] }))), el('div', { class: 'flow-cancelled' }, el('span', { text: 'Đã hủy' }), el('strong', { text: c.cancelled })));
    updateNextClient(); updateWorkload(); updateServiceChart(); drawRevenue();
  };

  const updateNextClient = () => {
    const root = $('#next-client'); if (!root) return;
    const next = data.appointments.filter(row => row.status === 'confirmed').sort((a, b) => a.time.localeCompare(b.time))[0];
    if (!next) { root.replaceChildren(el('p', { class: 'helper-text', text: 'Bạn không còn lịch đã xác nhận cần chuẩn bị trong ngày mẫu.' })); return; }
    root.replaceChildren(el('div', { class: 'next-time', text: next.time }), el('h3', { class: 'next-client-name', text: next.customer }), el('p', { class: 'next-client-service', text: `${next.name} · ${next.duration} phút` }), el('div', { class: 'next-client-meta' }, badge(next.status)));
  };
  const updateWorkload = () => {
    const root = $('#workload-chart'); if (!root) return;
    const people = data.people.filter(row => row.role === 'Kỹ thuật viên');
    const values = people.map(person => data.appointments.filter(row => row.staff_id === person.id && row.status !== 'cancelled').length);
    const max = Math.max(1, ...values);
    root.replaceChildren(...people.map((person, index) => {
      const fill = el('span', { class: 'workload-fill' }); fill.style.width = values[index] / max * 100 + '%';
      return el('div', { class: 'workload-item' }, el('strong', { text: person.name.replace(/^(Nguyễn|Trần|Lê|Võ) /, '') }), el('div', { class: 'workload-track', 'aria-hidden': 'true' }, fill), el('span', { text: values[index] + ' lịch' }));
    }));
  };
  const updateServiceChart = () => {
    const root = $('#service-donut'); if (!root) return;
    const groups = ['Chăm sóc da', 'Chăm sóc cơ thể', 'Tóc & da đầu'];
    const colors = ['#41694a', '#9bac86', '#d5dfc8'];
    const count = groups.map(group => data.appointments.filter(row => row.category === group && row.status !== 'cancelled').length);
    const total = count.reduce((a, b) => a + b, 0);
    let start = 0;
    const gradient = count.map((value, index) => { const end = start + value / Math.max(total, 1) * 100; const stop = `${colors[index]} ${start}% ${end}%`; start = end; return stop; }).join(',');
    const donut = el('div', { class: 'donut', role: 'img', 'aria-label': groups.map((group, index) => `${group}: ${count[index]} lịch`).join('; ') }, el('div', { class: 'donut-inner', 'aria-hidden': 'true' }, el('strong', { text: total }), el('span', { text: 'lịch phục vụ' })));
    donut.style.background = `conic-gradient(${gradient})`; root.replaceChildren(donut);
    $('#service-legend').replaceChildren(...groups.map((group, index) => {
      const swatch = el('span', { class: 'legend-swatch', 'aria-hidden': 'true' }); swatch.style.background = colors[index];
      return el('li', {}, swatch, el('span', { text: group }), el('strong', { text: count[index] }));
    }));
  };
  const drawRevenue = () => {
    const root = $('#revenue-chart'); if (!root) return;
    const rows = data.revenue.slice(-period);
    const total = sum(rows, 'value');
    $('#revenue-total').textContent = money(total);
    $('#revenue-period').textContent = `${dateLabel(rows[0].date)} – ${dateLabel(rows.at(-1).date)}`;
    kpis('#report-kpis', [
      ['Doanh thu trong kỳ', shortMoney(total) + ' đ', `${period} ngày · Theo số liệu mẫu`, 'wallet', true],
      ['Trung bình mỗi ngày', shortMoney(total / rows.length) + ' đ', 'Tổng doanh thu chia số ngày', 'chart'],
      ['Ngày cao nhất', shortMoney(Math.max(...rows.map(row => row.value))) + ' đ', 'Trong kỳ doanh thu đang chọn', 'calendar'],
      ['Doanh thu ngày mẫu', shortMoney(rows.at(-1).value) + ' đ', 'Riêng ngày 03/12/2026', 'check'],
    ]);
    const width = Math.max(250, root.clientWidth), height = 232, left = 42, right = 14, top = 20, bottom = 35;
    const max = Math.ceil(Math.max(...rows.map(row => row.value)) / 1000000) * 1000000;
    const x = index => left + index / (rows.length - 1) * (width - left - right);
    const y = value => height - bottom - value / max * (height - bottom - top);
    const ns = 'http://www.w3.org/2000/svg';
    const node = (tag, attrs = {}, text) => { const result = document.createElementNS(ns, tag); Object.entries(attrs).forEach(([key, value]) => result.setAttribute(key, value)); if (text !== undefined) result.textContent = text; return result; };
    const chart = node('svg', { viewBox: `0 0 ${width} ${height}`, role: 'img', 'aria-labelledby': 'revenue-chart-title revenue-chart-description' });
    chart.append(node('title', { id: 'revenue-chart-title' }, `Doanh thu ${period} ngày minh họa`), node('desc', { id: 'revenue-chart-description' }, `Tổng ${money(total)}. Số liệu từng ngày có trong bảng dưới biểu đồ.`));
    for (let index = 0; index <= 4; index++) {
      const value = max / 4 * index, py = y(value);
      chart.append(node('line', { x1: left, x2: width - right, y1: py, y2: py, stroke: '#e6ede2', 'stroke-dasharray': '3 5' }), node('text', { x: left - 9, y: py + 4, 'text-anchor': 'end', fill: '#7c8a77', 'font-size': 12 }, new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 }).format(value / 1000000) + 'tr'));
    }
    const line = rows.map((row, index) => `${index ? 'L' : 'M'}${x(index)},${y(row.value)}`).join(' ');
    chart.append(node('path', { d: `${line} L${x(rows.length - 1)},${height - bottom} L${left},${height - bottom} Z`, fill: '#edf4e7' }), node('path', { d: line, fill: 'none', stroke: '#527b4d', 'stroke-width': 2.4, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
    const labelCount = width < 420 ? 4 : 6;
    const indices = new Set(Array.from({ length: labelCount }, (_, index) => Math.round(index * (rows.length - 1) / (labelCount - 1))));
    rows.forEach((row, index) => {
      if (period === 7) { const point = node('circle', { cx: x(index), cy: y(row.value), r: 3.5, fill: '#527b4d', stroke: '#fff', 'stroke-width': 2 }); point.append(node('title', {}, `${dateLabel(row.date)}: ${money(row.value)}`)); chart.append(point); }
      if (indices.has(index)) chart.append(node('text', { x: x(index), y: height - 10, 'text-anchor': index === 0 ? 'start' : index === rows.length - 1 ? 'end' : 'middle', fill: '#7c8a77', 'font-size': 12 }, dateLabel(row.date).slice(0, 5)));
    });
    root.replaceChildren(chart);
    $('#revenue-data').replaceChildren(...rows.map(row => el('tr', {}, el('td', { text: dateLabel(row.date) }), el('td', { text: money(row.value) }))));
  };
  $$('[data-period]').forEach(button => button.addEventListener('click', () => {
    period = Number(button.dataset.period); $$('[data-period]').forEach(item => item.setAttribute('aria-pressed', String(item === button))); drawRevenue(); notify(`Đang xem doanh thu ${period} ngày minh họa.`);
  }));

  const dialog = $('#detail-dialog');
  $('#close-detail').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => { const rect = dialog.getBoundingClientRect(); if (event.target === dialog && (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom)) dialog.close(); });
  const details = rows => el('dl', {}, ...rows.map(([label, value]) => el('div', { class: 'detail-row' }, el('dt', { text: label }), el('dd', {}, value instanceof Node ? value : String(value)))));
  const action = (label, callback, style = '') => { const button = el('button', { type: 'button', class: 'button ' + style, text: label }); button.addEventListener('click', callback); return button; };
  const showDialog = (title, content, buttons = []) => {
    $('#dialog-title').textContent = title; $('#dialog-content').replaceChildren(content); $('#dialog-actions').replaceChildren(...buttons);
    if (!dialog.open) dialog.showModal();
  };
  const tables = [];
  const refresh = () => { tables.forEach(table => table.render()); updateMetrics(); };
  const showPayslip = row => showDialog(`Phiếu lương · ${row.staff}`, details([
    ['Kỳ lương', row.month], ['Trạng thái', badge(row.status)], ['Giờ công', row.hours + ' giờ'], ['Lương công', money(row.base)], ['Hoa hồng', money(row.commission)], ['Phụ cấp', money(row.allowance)], ['Khấu trừ', money(row.deduction)], ['Tổng trước thuế/BH', money(row.net)],
  ]));
  const showRecord = (kind, row) => {
    if (kind === 'payroll') { showPayslip(row); return; }
    if (kind === 'appointments') {
      const rows = [['Mã lịch', '#LH' + row.id], ['Khách hàng', row.customer], ['Dịch vụ', row.name], ['Thời gian', `${row.time} · ${dateLabel(row.date)}`], ['Thời lượng', row.duration + ' phút'], ['Nhân viên', row.staff], ['Trạng thái', badge(row.status)]];
      if (data.role === 'admin') rows.push(['Giá minh họa', money(row.price)]);
      const next = { pending: ['Xác nhận thử', 'confirmed'], confirmed: ['Bắt đầu phục vụ thử', 'in_progress'], in_progress: ['Hoàn tất phục vụ thử', 'completed'] }[row.status];
      const buttons = [];
      if (next && (data.role === 'admin' || row.status !== 'pending')) buttons.push(action(next[0], () => { row.status = next[1]; dialog.close(); refresh(); notify('Đã cập nhật trạng thái thử. Không thay đổi lịch hẹn thật.'); }));
      if (data.role === 'admin' && ['pending', 'confirmed'].includes(row.status)) buttons.push(action('Hủy lịch thử', () => { row.status = 'cancelled'; dialog.close(); refresh(); notify('Đã hủy lịch trong bản thử.'); }, 'button-danger'));
      showDialog(`Lịch hẹn #LH${row.id}`, details(rows), buttons);
    } else if (kind === 'attendance') {
      const rows = [['Nhân viên', row.staff], ['Ngày làm', dateLabel(row.date)], ['Ca được xếp', row.planned], ['Giờ vào thực tế', row.start], ['Giờ ra thực tế', row.end], ['Công đã duyệt', row.status === 'approved' ? hours(row.minutes) : 'Chưa duyệt'], ['Trạng thái', badge(row.status, kind)], ['Đối chiếu', row.reason]];
      const buttons = [];
      if (data.role === 'admin' && row.status !== 'approved' && row.end !== 'Chưa chấm ra') buttons.push(action('Duyệt công thử', () => { row.status = 'approved'; row.minutes = row.start === '09:12' ? 468 : 480; row.reason = 'Đã đối chiếu trong bản thử'; dialog.close(); refresh(); notify('Đã duyệt thử theo giờ mẫu. Không ghi công hoặc tính lương thật.'); }));
      const content = el('div', {}, details(rows));
      if (row.end === 'Chưa chấm ra') content.append(el('p', { class: 'info-box', text: 'Ca chưa có giờ ra. Chỉ xem thông tin, chưa thể duyệt công trong bản thử.' }));
      showDialog('Đối chiếu công · ' + dateLabel(row.date), content, buttons);
    } else {
      const assigned = data.appointments.filter(item => item.staff_id === row.id);
      const schedule = el('div', { class: 'dialog-staff-schedule' }, el('h3', { text: 'Lịch khách được phân công' }));
      if (!assigned.length) schedule.append(el('p', { text: 'Chưa có lịch khách được giao trong ngày mẫu.' }));
      assigned.forEach(item => schedule.append(el('p', {}, el('strong', { text: `${item.time} · ${item.customer}` }), el('span', { text: `${item.name} · ${labels[item.status]}` }))));
      const content = el('div', {}, details([['Vai trò', row.role], ['Ca làm', row.shift], ['Trạng thái', badge(row.state)]]), schedule);
      showDialog(row.name, content, [el('a', { class: 'button button-outline', href: '/preview/ui/admin/appointments?q=' + encodeURIComponent(row.name), text: 'Xem lịch hẹn được giao' })]);
    }
  };
  const column = (key, label, text, render = null) => ({ key, label, text, render });
  const definition = (kind, compact) => {
    if (kind === 'appointments') {
      const columns = [
        column('time', 'Giờ hẹn', row => row.time, row => cellText(row.time, row.duration + ' phút')),
        column('customer', 'Khách hàng', row => row.customer, row => cellText(row.customer, '#LH' + row.id)),
        column('name', 'Dịch vụ', row => row.name),
      ];
      if (data.role === 'admin' && !compact) columns.push(column('staff', 'Nhân viên', row => row.staff), column('price', 'Giá minh họa', row => row.price, row => el('span', { class: 'cell-nowrap', text: money(row.price) })));
      columns.push(column('status', 'Trạng thái', row => labels[row.status], row => badge(row.status)));
      return { rows: () => data.appointments, columns, statuses: ['pending', 'confirmed', 'in_progress', 'completed', 'cancelled'], state: 'status', sort: 'time', title: row => row.customer, subtitle: row => `#LH${row.id} · ${row.time} · ${row.duration} phút` };
    }
    if (kind === 'staff') return { rows: () => data.people, state: 'state', statuses: ['working', 'break', 'off'], sort: 'name', title: row => row.name, subtitle: row => row.role, columns: [
      column('name', 'Nhân viên', row => row.name, row => el('div', { class: 'cell-person' }, el('span', { class: 'avatar', 'aria-hidden': 'true', text: row.initials }), cellText(row.name, '#NV00' + row.id))),
      column('role', 'Vai trò', row => row.role), column('shift', 'Ca làm', row => row.shift),
      column('workload', 'Lịch được giao', row => data.appointments.filter(item => item.staff_id === row.id && item.status !== 'cancelled').length),
      column('state', 'Trạng thái', row => labels[row.state], row => badge(row.state)),
    ] };
    if (kind === 'attendance') {
      const columns = [column('date', 'Ngày làm', row => row.date, row => cellText(dateLabel(row.date)))];
      if (data.role === 'admin') columns.push(column('staff', 'Nhân viên', row => row.staff));
      columns.push(column('planned', 'Giờ ca', row => row.planned), column('start', 'Giờ vào', row => row.start), column('end', 'Giờ ra', row => row.end), column('minutes', 'Công đã duyệt', row => row.status === 'approved' ? hours(row.minutes) : 'Chưa duyệt'), column('status', 'Trạng thái', row => statusText(row.status, kind), row => badge(row.status, kind)));
      return { rows: () => data.attendance, columns, statuses: ['pending', 'needs_review', 'approved'], state: 'status', sort: 'date', title: row => data.role === 'admin' ? row.staff : dateLabel(row.date), subtitle: row => data.role === 'admin' ? dateLabel(row.date) + ' · Ca ' + row.planned : 'Ca ' + row.planned };
    }
    return { rows: () => data.payroll, state: 'status', statuses: ['draft', 'locked'], sort: 'staff', title: row => row.staff, subtitle: row => 'Kỳ ' + row.month, columns: [
      column('staff', 'Nhân viên', row => row.staff), column('base', 'Lương công', row => row.base, row => el('span', { class: 'cell-nowrap', text: money(row.base) })),
      column('commission', 'Hoa hồng', row => row.commission, row => el('span', { class: 'cell-nowrap', text: money(row.commission) })),
      column('allowance', 'Phụ cấp', row => row.allowance, row => el('span', { class: 'cell-nowrap', text: money(row.allowance) })),
      column('deduction', 'Khấu trừ', row => row.deduction, row => el('span', { class: 'cell-nowrap', text: money(row.deduction) })),
      column('net', 'Tổng trước thuế/BH', row => row.net, row => el('strong', { class: 'cell-nowrap', text: money(row.net) })),
      column('status', 'Trạng thái', row => labels[row.status], row => badge(row.status)),
    ] };
  };

  $$('[data-listing]').forEach(root => {
    const kind = root.dataset.listing, config = definition(kind, root.dataset.compact === 'true');
    const search = $('[data-table-search]', root), status = $('[data-table-status]', root), size = $('[data-page-size]', root);
    const query = new URLSearchParams(location.search);
    search.value = query.get('q') || '';
    config.statuses.forEach(value => status.append(el('option', { value, text: statusText(value, kind) })));
    status.value = config.statuses.includes(query.get('status')) ? query.get('status') : '';
    size.value = ['5', '10', '25'].includes(query.get('size')) ? query.get('size') : '5';
    let currentPage = Math.max(1, Number(query.get('page')) || 1), sortKey = config.sort, direction = kind === 'attendance' ? -1 : 1;
    let filtered = [];
    const saveQuery = () => {
      const url = new URL(location.href);
      for (const [key, value] of [['q', search.value], ['status', status.value], ['size', size.value === '5' ? '' : size.value], ['page', currentPage > 1 ? String(currentPage) : '']]) {
        if (value) url.searchParams.set(key, value); else url.searchParams.delete(key);
      }
      history.replaceState(null, '', url);
    };
    const render = () => {
      const q = normalize(search.value);
      filtered = config.rows().filter(row => (!status.value || row[config.state] === status.value) && normalize(Object.values(row).join(' ') + ' ' + statusText(row[config.state], kind) + (row.date ? ' ' + dateLabel(row.date) : '')).includes(q));
      const sorter = config.columns.find(item => item.key === sortKey);
      filtered.sort((a, b) => {
        const av = sorter.text(a), bv = sorter.text(b);
        return direction * (typeof av === 'number' && typeof bv === 'number' ? av - bv : String(av).localeCompare(String(bv), 'vi'));
      });
      const totalPages = Math.max(1, Math.ceil(filtered.length / Number(size.value)));
      currentPage = Math.min(totalPages, Math.max(1, currentPage));
      const visible = filtered.slice((currentPage - 1) * Number(size.value), currentPage * Number(size.value));
      const head = el('tr');
      config.columns.forEach(item => {
        const button = el('button', { type: 'button', class: 'column-sort', 'data-sort-key': item.key, 'aria-label': 'Sắp xếp theo ' + item.label.toLowerCase(), text: item.label });
        button.addEventListener('click', () => { direction = sortKey === item.key ? -direction : 1; sortKey = item.key; render(); $(`[data-sort-key="${item.key}"]`, root).focus(); });
        head.append(el('th', { scope: 'col', 'aria-sort': sortKey === item.key ? direction === 1 ? 'ascending' : 'descending' : 'none' }, button));
      });
      head.append(el('th', { scope: 'col', text: 'Chi tiết' })); $('[data-table-head]', root).replaceChildren(head);
      $('[data-table-body]', root).replaceChildren(...visible.map(row => {
        const tr = el('tr');
        config.columns.forEach(item => tr.append(el('td', {}, item.render ? item.render(row) : String(item.text(row)))));
        const button = action('Xem', () => showRecord(kind, row), 'button-quiet'); button.setAttribute('aria-label', 'Xem chi tiết ' + (personName(row) || row.id));
        tr.append(el('td', {}, button)); return tr;
      }));
      $('[data-table-cards]', root).replaceChildren(...visible.map(row => {
        const primaryKey = kind === 'appointments' ? 'customer' : kind === 'staff' ? 'name' : data.role === 'admin' ? 'staff' : 'date';
        const card = el('article', { class: 'record-card' }, el('div', { class: 'record-top' }, el('div', {}, el('h3', { class: 'record-title', text: config.title(row) }), el('span', { class: 'record-subtitle', text: config.subtitle(row) })), badge(row[config.state], kind)));
        const fields = config.columns.filter(item => ![primaryKey, config.state].includes(item.key) && !(kind === 'appointments' && item.key === 'time'));
        card.append(el('div', { class: 'record-fields' }, ...fields.map(item => el('div', { class: 'record-field' }, el('span', { text: item.label }), el('span', { text: ['base', 'commission', 'allowance', 'deduction', 'net', 'price'].includes(item.key) ? money(item.text(row)) : item.key === 'date' ? dateLabel(row.date) : item.text(row) })))));
        const button = action(kind === 'payroll' ? 'Xem phiếu lương' : 'Xem chi tiết', () => showRecord(kind, row), 'button-outline'); button.setAttribute('aria-label', button.textContent + ' ' + (personName(row) || row.id));
        card.append(button); return card;
      }));
      $('[data-empty]', root).hidden = filtered.length > 0;
      $('[data-table-count]', root).textContent = `${filtered.length} kết quả${q || status.value ? ' phù hợp' : ''} · ${config.rows().length} bản ghi mẫu`;
      $('[data-reset]', root).hidden = !q && !status.value;
      $('[data-page-info]', root).textContent = `${currentPage} / ${totalPages}`;
      $('[data-prev]', root).disabled = currentPage <= 1; $('[data-next]', root).disabled = currentPage >= totalPages;
      saveQuery();
    };
    search.addEventListener('input', () => { currentPage = 1; render(); });
    status.addEventListener('change', () => { currentPage = 1; render(); });
    size.addEventListener('change', () => { currentPage = 1; render(); });
    $('[data-reset]', root).addEventListener('click', () => { search.value = ''; status.value = ''; currentPage = 1; render(); search.focus(); });
    $('[data-prev]', root).addEventListener('click', () => { currentPage--; render(); });
    $('[data-next]', root).addEventListener('click', () => { currentPage++; render(); });
    $('[data-export]', root)?.addEventListener('click', () => {
      const csv = value => '"' + String(/^[=+\-@\t\r]/.test(String(value)) ? "'" + value : value).replace(/"/g, '""') + '"';
      const rows = [config.columns.map(item => item.label), ...filtered.map(row => config.columns.map(item => item.text(row)))];
      const blob = new Blob(['\uFEFF' + rows.map(row => row.map(csv).join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob), link = el('a', { href: url, download: `binspa-${kind}-mau.csv` });
      document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000); notify(`Đã xuất ${filtered.length} dòng dữ liệu minh họa theo bộ lọc.`);
    });
    tables.push({ render }); render();
  });

  if ($('#punch-demo')) $('#punch-demo').addEventListener('click', () => {
    showDialog('Chấm ra trong bản thử', el('div', { class: 'info-box', text: 'Bạn đang thử nút chấm ra. Giờ 18:00 sẽ được hiển thị làm ví dụ; không gửi vị trí, không ghi nhận giờ công thật.' }), [action('Xác nhận chấm ra thử', () => {
      $('#punch-out-time').textContent = '18:00 (mẫu)'; $('#shift-status').textContent = 'Đã kết thúc ca thử'; $('#punch-demo').textContent = 'Đã chấm ra thử'; $('#punch-demo').disabled = true; dialog.close(); notify('Đã mô phỏng chấm ra. Không ghi dữ liệu thật.');
    })]);
  });
  if ($('#open-payslip')) $('#open-payslip').addEventListener('click', () => showPayslip(data.payroll[0]));
  const breakdown = $('#income-breakdown');
  if (breakdown) {
    const row = data.payroll[0];
    const parts = [['Lương theo giờ công', row.base], ['Hoa hồng dịch vụ', row.commission], ['Phụ cấp', row.allowance], ['Khấu trừ', row.deduction], ['Tổng trước thuế/BH', row.net]];
    breakdown.replaceChildren(...parts.map(([label, value], index) => el('div', { class: 'breakdown-row' + (index === 4 ? ' is-total' : '') }, el('dt', { text: label }), el('dd', { text: money(value) }))));
    $('#income-bars').replaceChildren(...parts.slice(0, 3).map(([label, value]) => {
      const bar = el('span', { class: 'workload-fill' }); bar.style.width = value / row.net * 100 + '%';
      return el('div', {}, el('div', { class: 'income-bar-header' }, el('span', { text: label }), el('strong', { text: money(value) })), el('div', { class: 'workload-track', 'aria-hidden': 'true' }, bar));
    }));
  }

  if ($('#week-calendar')) {
    let selectedDate = data.date;
    let weekStart = addDays(data.date, -3);
    const renderWeek = () => {
      $('#week-range').textContent = `${dateLabel(weekStart)} – ${dateLabel(addDays(weekStart, 6))}`;
      $('#week-calendar').replaceChildren(...Array.from({ length: 7 }, (_, index) => {
        const value = addDays(weekStart, index), shift = data.shifts.find(item => item.date === value);
        const day = el('button', { type: 'button', class: 'calendar-day' + (value === data.date ? ' is-today' : '') + (shift?.off ? ' is-off' : ''), 'aria-pressed': String(value === selectedDate), 'aria-label': `${index === 6 ? 'Chủ nhật' : 'Thứ ' + (index + 2)}, ${dateLabel(value)}` },
          el('span', { class: 'weekday', text: index === 6 ? 'CN' : 'T' + (index + 2) }), el('span', { class: 'day-number', text: Number(value.slice(-2)) }), el('span', { class: 'day-shift', text: !shift ? 'Chưa xếp ca' : shift.off ? 'Ngày nghỉ' : `${shift.start}–${shift.end}` }));
        day.addEventListener('click', () => { selectedDate = value; renderWeek(); $(`[aria-label$="${dateLabel(value)}"]`, $('#week-calendar')).focus(); }); return day;
      }));
      const shift = data.shifts.find(item => item.date === selectedDate);
      $('#selected-shift').replaceChildren(el('div', {}, el('strong', { text: dateLabel(selectedDate) + (!shift ? ' · Chưa có lịch ca' : shift.off ? ' · Ngày nghỉ' : ` · ${shift.start}–${shift.end}`) }), el('p', { text: !shift ? 'Chưa có dữ liệu ca mẫu trong ngày này.' : shift.off ? 'Không có ca làm được xếp trong ngày.' : shift.branch })), el('span', { class: 'badge badge-' + (!shift || shift.off ? 'gray' : 'green'), text: !shift ? 'Chưa xếp ca' : shift.off ? 'Nghỉ' : 'Đã xếp ca' }));
    };
    $('#previous-week').addEventListener('click', () => { weekStart = addDays(weekStart, -7); selectedDate = addDays(selectedDate, -7); renderWeek(); });
    $('#next-week').addEventListener('click', () => { weekStart = addDays(weekStart, 7); selectedDate = addDays(selectedDate, 7); renderWeek(); });
    $('#current-week').addEventListener('click', () => { selectedDate = data.date; weekStart = addDays(data.date, -3); renderWeek(); });
    renderWeek();
  }
  updateMetrics();
  if ($('#revenue-chart')) {
    const observer = new ResizeObserver(() => drawRevenue()); observer.observe($('#revenue-chart'));
  }
})();
