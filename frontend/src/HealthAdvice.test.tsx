import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { HealthAdvice } from './components';

it('lists only the booked services that carry health advice', () => {
  const html = renderToStaticMarkup(<HealthAdvice items={[
    { name: 'Peel da', advice: 'Không phù hợp với người đang mang thai.' },
    { name: 'Gội đầu', advice: null },
    { name: 'Nail', advice: '  ' },
  ]} />);
  expect(html).toContain('Lời khuyên sức khỏe');
  expect(html).toContain('<strong>Peel da:</strong> Không phù hợp với người đang mang thai.');
  expect(html).not.toContain('Gội đầu');
  expect(html).not.toContain('Nail');
});

it('renders nothing when no service has advice', () => {
  expect(renderToStaticMarkup(<HealthAdvice items={[{ name: 'Gội đầu' }]} />)).toBe('');
});
