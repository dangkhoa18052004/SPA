export type PublicService = { madv: number; tendv: string; mota?: string; gia: number | string | null; thoiluong?: number; anhdichvu?: string | null; image_url?: string | null; category_name?: string | null;
  regular_price?: number | string; discount_percent?: number | string; discount_ends_at?: string | null; discount_label?: string };
export const escapeHtml = (value: unknown) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
export function price(value: PublicService['gia'] | undefined) {
  return value === null || value === undefined || value === '' || !Number.isFinite(Number(value))
    ? 'Liên hệ' : new Intl.NumberFormat('vi-VN', {style:'currency',currency:'VND'}).format(Number(value));
}
export function serviceCard(service: PublicService, category = service.category_name || 'Chưa phân loại') {
  const id = Number(service.madv), name = escapeHtml(service.tendv);
  const image = escapeHtml(serviceImage(service));
  return `<article class="service-card" data-service-id="${id}">
    <a href="/services/${id}" class="service-image-container" tabindex="-1" aria-hidden="true"><img class="service-image" src="${image}" alt="" width="640" height="480" loading="lazy" onerror="this.onerror=null;this.src='/static/images/service-placeholder.svg'"></a>
    <div class="service-content">${category ? `<span class="service-category">${escapeHtml(category)}</span>` : ''}
    <h3 class="service-name"><a href="/services/${id}">${name}</a></h3>
    <p class="service-description">${escapeHtml(service.mota || '')}</p>
    <div class="service-meta"><span class="service-price">${servicePrice(service)}</span>${service.thoiluong ? `<span class="service-duration">${Number(service.thoiluong)} phút</span>` : ''}</div>
    <div class="service-actions"><a class="btn btn-primary" href="/appointments/create?service=${id}" aria-label="Đặt lịch ${name}">Đặt lịch</a><a class="btn btn-outline" href="/services/${id}" aria-label="Chi tiết ${name}">Chi tiết</a></div>
    </div></article>`;
}

export function servicePrice(service: PublicService) {
  const discounted = Number(service.discount_percent) > 0 && service.regular_price != null;
  return `${discounted ? `<del class="service-original-price">${price(service.regular_price)}</del> ` : ''}<strong>${price(service.gia)}</strong>${discounted ? `<small class="service-discount-label">${escapeHtml(service.discount_label || 'Giảm giá')} · -${escapeHtml(service.discount_percent)}%</small>` : ''}`;
}

declare global {
  interface Window { CustomerCatalog?: { serviceCard: typeof serviceCard; servicePrice: typeof servicePrice; escapeHtml: typeof escapeHtml; price: typeof price; serviceImage: typeof serviceImage } }
}

/** Show the catalogue photo; an illustration is only a missing-photo fallback. */
export function serviceImage(service: Pick<PublicService,'tendv'|'category_name'|'image_url'|'anhdichvu'>) {
  if (service.image_url?.trim()) return service.image_url.trim();
  if (service.anhdichvu?.trim()) {
    const image = service.anhdichvu.trim();
    return image.startsWith('data:image/') ? image : `data:image/jpeg;base64,${image}`;
  }
  const text = `${service.category_name || ''} ${service.tendv}`.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const kind = /nail|mong|tay/.test(text) ? 'hands' : /chan/.test(text) ? 'feet' : /toc|goi dau/.test(text) ? 'hair' : /da|mun|mat|facial/.test(text) ? 'face' : /body|co the/.test(text) ? 'body' : 'relax';
  return `/static/images/services/${kind}.svg`;
}
