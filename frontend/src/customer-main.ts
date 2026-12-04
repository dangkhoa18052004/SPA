import './customer/tokens.css';
import './customer/public.css';
import './customer/language';
import { serviceCard, servicePrice, escapeHtml, price, serviceImage } from './customer/catalog';

window.CustomerCatalog = { serviceCard, servicePrice, escapeHtml, price, serviceImage };

// A pasted SMS/email code fills the existing six-input OTP contract.
const otpInputs = [...document.querySelectorAll<HTMLInputElement>('.otp-input')];
otpInputs.forEach((input, index) => {
  input.inputMode = 'numeric';
  input.setAttribute('aria-label', `Chữ số OTP ${index + 1}`);
  input.autocomplete = index === 0 ? 'one-time-code' : 'off';
  input.addEventListener('paste', event => {
    const code = event.clipboardData?.getData('text').replace(/\D/g, '') || '';
    if (!code) return;
    event.preventDefault();
    [...code].slice(0, otpInputs.length - index).forEach((digit, offset) => { otpInputs[index + offset].value = digit; });
    otpInputs[Math.min(index + code.length, otpInputs.length) - 1].focus();
  });
});

// Jinja and legacy scripts retain DOM ownership. This entry adds semantics only.
document.querySelectorAll<HTMLAnchorElement>('.navbar .nav-link, .mobile-bottom-nav a').forEach(link => {
  const target = new URL(link.href);
  const active = !target.hash && (target.pathname === location.pathname ||
    target.pathname !== '/' && location.pathname.startsWith(`${target.pathname}/`));
  if (active) link.setAttribute('aria-current', 'page');
  if (link.classList.contains('nav-link') && target.pathname === '/packages') link.textContent = 'Gói dịch vụ';
});

const music = document.getElementById('musicFloat');
if (music) {
  music.setAttribute('role', 'button');
  music.tabIndex = 0;
  music.setAttribute('aria-label', 'Bật hoặc tắt nhạc thư giãn');
  music.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); music.click(); } });
}
const avatarUpload = document.querySelector<HTMLElement>('.avatar-upload');
if (avatarUpload) {
  avatarUpload.setAttribute('role', 'button');
  avatarUpload.setAttribute('aria-label', 'Thay ảnh đại diện');
  avatarUpload.tabIndex = 0;
  avatarUpload.addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); document.getElementById('avatarInput')?.click(); } });
}

for (const [buttonId, panelId] of [['userBtn', 'userDropdown'], ['langBtn', 'langDropdown'], ['chatFloat', 'chatBox']]) {
  const button = document.getElementById(buttonId);
  const panel = document.getElementById(panelId);
  if (!button || !panel) continue;
  button.setAttribute('aria-controls', panelId);
  const sync = () => button.setAttribute('aria-expanded', String(panel.classList.contains('show')));
  sync();
  new MutationObserver(sync).observe(panel, { attributes: true, attributeFilter: ['class'] });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && panel.classList.contains('show')) {
      panel.classList.remove('show');
      button.focus();
    }
  });
}

const homePackages = document.getElementById('home-packages');
if (homePackages) {
  const loadPackages = async () => {
    try {
      const response = await fetch('/api/packages', {headers:{Accept:'application/json'}});
      if (!response.ok) throw new Error();
      const data = await response.json();
      const packages = (data.packages || []).filter((p:{active:boolean;customer_sale_enabled:boolean}) => p.active && p.customer_sale_enabled).slice(0,3);
      homePackages.innerHTML = packages.length ? packages.map((p:{magoi:number;tengoi:string;giagoi:string;image_url?:string|null;items:{tendv:string;total_sessions:number}[]}) => `<article data-package-id="${Number(p.magoi)}"><img class="home-package-image" src="${escapeHtml(p.image_url || '/static/images/default-package.svg')}" alt="${escapeHtml(p.tengoi)}" width="640" height="480" loading="lazy" onerror="this.onerror=null;this.src='/static/images/default-package.svg'"><h3>${escapeHtml(p.tengoi)}</h3><ul>${p.items.map(i=>`<li>${escapeHtml(i.tendv)} · ${Number(i.total_sessions)} buổi</li>`).join('')}</ul><strong>${price(p.giagoi)}</strong><a class="btn btn-outline" href="/packages/${Number(p.magoi)}">Xem chi tiết gói</a></article>`).join('') : '<p>Chưa có gói đang bán. Bạn có thể đặt dịch vụ từng lần.</p>';
    } catch {
      homePackages.innerHTML = '<p>Chưa tải được gói chăm sóc.</p><button type="button" class="btn btn-outline">Thử lại</button>';
      homePackages.querySelector('button')?.addEventListener('click',loadPackages);
    }
  };
  void loadPackages();
}
