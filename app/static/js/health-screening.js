/* Câu hỏi sức khỏe trước khi AI gợi ý dịch vụ hoặc đặt lịch (AI chat và trang soi da). */
(function () {
    'use strict';
    // Cùng mã với CONDITIONS trong app/services/health_screening.py.
    const OPTIONS = [
        ['pregnant', 'Đang mang thai'],
        ['breastfeeding', 'Đang cho con bú'],
        ['allergy', 'Dị ứng mỹ phẩm, tinh dầu hoặc thành phần'],
        ['skin_condition', 'Bệnh da, vết thương hở hoặc da đang kích ứng'],
        ['medication', 'Đang dùng thuốc điều trị (thuốc trị mụn dạng uống, thuốc chống đông...)'],
        ['recent_procedure', 'Vừa làm thủ thuật thẩm mỹ (tiêm, laser, peel...)'],
        ['other', 'Tình trạng sức khỏe khác (tim mạch, máy tạo nhịp, động kinh...)'],
    ];
    const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

    function form(title) {
        return `<fieldset class="health-check" data-health>
            <legend>${esc(title || 'Bạn có đang gặp tình trạng nào dưới đây không?')}</legend>
            <label><input type="checkbox" value="none" data-health-none> Không, tôi không có tình trạng nào dưới đây</label>
            ${OPTIONS.map(([code, label]) => `<label><input type="checkbox" value="${code}"> ${esc(label)}</label>`).join('')}
            <input type="text" class="health-check-detail" maxlength="200" data-health-detail hidden
                aria-label="Ghi rõ tình trạng" placeholder="Ghi rõ nếu có, ví dụ: dị ứng tinh dầu oải hương">
        </fieldset>`;
    }

    function bind(root, onChange) {
        const none = root.querySelector('[data-health-none]');
        const detail = root.querySelector('[data-health-detail]');
        const conditions = [...root.querySelectorAll('input[type="checkbox"]:not([data-health-none])')];
        root.addEventListener('change', event => {
            if (event.target === none && none.checked) conditions.forEach(input => { input.checked = false; });
            else if (event.target.type === 'checkbox' && event.target.checked) none.checked = false;
            detail.hidden = !conditions.some(input => input.checked);
            onChange?.();
        });
        detail.addEventListener('input', () => onChange?.());
    }

    /** {conditions, detail}, hoặc null khi khách chưa trả lời. */
    function read(root) {
        const checked = [...root.querySelectorAll('input[type="checkbox"]:checked')].map(input => input.value);
        if (!checked.length) return null;
        const detail = root.querySelector('[data-health-detail]');
        return { conditions: checked, detail: checked.includes('none') ? '' : detail.value.trim() };
    }

    window.HealthScreening = { OPTIONS, form, bind, read };
})();
