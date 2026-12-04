import { expect, it } from 'vitest';
import { price, serviceCard, servicePrice, serviceImage } from './catalog';

it('renders API text as text and preserves the booking service id', () => {
  const html = serviceCard({madv:7,tendv:'<img src=x onerror=alert(1)>',mota:'" onclick="alert(2)',gia:0});
  expect(html).toContain('&lt;img');
  expect(html).not.toContain('<img src=x');
  expect(html).toContain('/appointments/create?service=7');
  expect(html).not.toMatch(/<[^>]*\sonclick\s*=/i);
});
it('distinguishes zero from a missing price', () => {
  expect(price(0)).toContain('0');
  expect(price(null)).toBe('Liên hệ');
  expect(price('invalid')).toBe('Liên hệ');
});
it('uses the API photo instead of a placeholder and avoids embedding a legacy blob', () => {
  const html = serviceCard({madv:7,tendv:'Massage',gia:100000,image_url:'/api/services/7/image',anhdichvu:'legacy-photo'});
  expect(html).toContain('src="/api/services/7/image"');
  expect(html).not.toContain('legacy-photo');
});
it('shows old and new prices only for an eligible quote and escapes labels', () => {
  expect(servicePrice({madv:1,tendv:'A',gia:'180000',regular_price:'200000',discount_percent:'10',discount_label:'<script>'})).toContain('<del');
  expect(servicePrice({madv:1,tendv:'A',gia:'180000',regular_price:'200000',discount_percent:'10',discount_label:'<script>'})).not.toContain('<script>');
  expect(servicePrice({madv:1,tendv:'A',gia:'200000'})).not.toContain('<del');
});

it('preserves legacy image payloads and falls back only for missing photos',()=>{
  expect(serviceImage({tendv:'Massage',anhdichvu:'abc123'})).toBe('data:image/jpeg;base64,abc123');
  expect(serviceImage({tendv:'Massage',anhdichvu:'data:image/png;base64,abc123'})).toBe('data:image/png;base64,abc123');
  expect(serviceImage({tendv:'Massage',image_url:null,anhdichvu:null})).toBe('/static/images/services/relax.svg');
});
it('escapes photo URLs when composing catalogue markup',()=>{
  const html=serviceCard({madv:7,tendv:'Massage',gia:100000,image_url:'/api/services/7/image?tag=" onload="bad'});
  expect(html).toContain('&quot;');
  expect(html).not.toContain(' onload="bad');
});
