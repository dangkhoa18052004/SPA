/* Preview-only interactions. No API calls, persistent storage or real appointments. */
(() => {
  'use strict';
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const money = (value) => `${new Intl.NumberFormat('vi-VN').format(value)} đ`;
  const normalize = (value) => value.toLocaleLowerCase('vi').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').trim();

  if (document.body.dataset.screen === 'services') {
    let category = 'all';
    const search = $('#service-search');
    const cards = $$('[data-service-card]');
    const update = () => {
      const query = normalize(search.value);
      let count = 0;
      cards.forEach((card) => {
        const visible = (category === 'all' || card.dataset.category === category) && normalize(card.dataset.search).includes(query);
        card.hidden = !visible;
        if (visible) count++;
      });
      $('#result-count').textContent = `${count} dịch vụ`;
      $('#empty-state').hidden = count > 0;
    };
    const setCategory = (value) => {
      category = value;
      $$('[data-filter]').forEach((button) => {
        const active = button.dataset.filter === category;
        button.classList.toggle('active', active);
        button.setAttribute('aria-pressed', String(active));
      });
      update();
    };
    $$('[data-filter]').forEach((button) => button.addEventListener('click', () => setCategory(button.dataset.filter)));
    search.addEventListener('input', update);
    $('#reset-filters').addEventListener('click', () => { search.value = ''; setCategory('all'); search.focus(); });
  }

  if (document.body.dataset.screen !== 'booking') return;
  const services = JSON.parse($('#preview-services').textContent);
  const form = $('#booking-form');
  const date = $('#booking-date');
  const error = $('#booking-error');
  let step = 1;
  const localToday = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
  const part = (type) => localToday.find((item) => item.type === type).value;
  const today = `${part('year')}-${part('month')}-${part('day')}`;
  date.min = today;
  const selected = () => services.filter((service) => form.querySelector(`input[name="service"][value="${service.id}"]`).checked);
  const time = () => form.querySelector('input[name="time"]:checked')?.value || '';
  const totals = () => selected().reduce((total, service) => ({ price: total.price + service.price, minutes: total.minutes + service.minutes }), { price: 0, minutes: 0 });
  const dateLabel = () => {
    if (!date.value) return 'Chưa chọn';
    const [year, month, day] = date.value.split('-');
    return `${day}/${month}/${year}`;
  };
  const showError = (message) => { error.textContent = message; error.hidden = false; error.scrollIntoView({ block: 'center' }); };
  const update = () => {
    const chosen = selected();
    const total = totals();
    const list = $('#summary-items');
    list.replaceChildren();
    if (!chosen.length) {
      const empty = document.createElement('p');
      empty.className = 'muted'; empty.textContent = 'Chọn dịch vụ để xem tóm tắt tại đây.'; list.append(empty);
    }
    chosen.forEach((service) => {
      const row = document.createElement('div'); row.className = 'summary-service';
      const name = document.createElement('span'); name.textContent = service.name;
      const price = document.createElement('span'); price.textContent = money(service.price);
      row.append(name, price); list.append(row);
    });
    $('#summary-date').textContent = `${dateLabel()}${time() ? ` · ${time()}` : ''}`;
    $('#summary-duration').textContent = `${total.minutes} phút`;
    $('#summary-total').textContent = money(total.price);
    $('#mobile-total').textContent = money(total.price);
    error.hidden = true;
  };
  const setStep = (value) => {
    step = value;
    $$('[data-step]').forEach((section) => {
      const active = Number(section.dataset.step) === value;
      section.hidden = !active;
      section.querySelectorAll('input').forEach((input) => { input.disabled = !active; });
    });
    $$('[data-step-label]').forEach((label) => {
      const number = Number(label.dataset.stepLabel);
      if (number === value) label.setAttribute('aria-current', 'step'); else label.removeAttribute('aria-current');
      label.classList.toggle('completed', number < value);
    });
    $('#booking-next').textContent = value === 1 ? 'Tiếp tục' : 'Xác nhận bản thử';
    error.hidden = true;
  };
  const populateReview = () => {
    const total = totals();
    $('#review-services').textContent = selected().map((service) => service.name).join(', ');
    $('#review-date').textContent = dateLabel();
    $('#review-time').textContent = time();
    $('#review-duration').textContent = `${total.minutes} phút`;
    $('#review-total').textContent = money(total.price);
  };
  // The service query is allow-listed against the illustrative catalogue.
  const initialService = new URLSearchParams(location.search).get('service');
  if (services.some((service) => service.id === initialService)) {
    form.querySelector(`input[name="service"][value="${initialService}"]`).checked = true;
  }
  form.addEventListener('change', update);
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    if (step === 1) {
      if (!selected().length) { showError('Bạn hãy chọn ít nhất một dịch vụ để tiếp tục.'); return; }
      if (!date.value || date.value < today || !time()) { showError('Bạn hãy chọn ngày từ hôm nay và một khung giờ bắt đầu.'); return; }
      populateReview(); setStep(2); $('#review-heading').focus();
      $('#review-heading').scrollIntoView({ block: 'start' });
    } else {
      const total = totals();
      $('#success-summary').textContent = `${dateLabel()} · ${time()} · ${total.minutes} phút · ${money(total.price)} (minh họa)`;
      setStep(3); $('#booking-layout').hidden = true; $('#booking-success').hidden = false;
      document.body.classList.add('booking-complete'); $('#success-heading').focus();
      $('#booking-success').scrollIntoView({ block: 'center' });
    }
  });
  $('#edit-booking').addEventListener('click', () => {
    setStep(1); form.querySelector('input[name="service"]').focus(); form.scrollIntoView({ block: 'start' });
  });
  $('#restart-booking').addEventListener('click', () => {
    form.reset(); setStep(1); update(); $('#booking-layout').hidden = false; $('#booking-success').hidden = true;
    document.body.classList.remove('booking-complete'); form.querySelector('input[name="service"]').focus();
    form.scrollIntoView({ block: 'start' });
  });
  update();
})();
