(() => {
    const trigger = document.getElementById('customerSupport');
    if (!trigger) return;
    const close = () => { document.body.classList.remove('support-menu-open'); trigger.setAttribute('aria-expanded', 'false'); };
    trigger.addEventListener('click', () => {
        const open = document.body.classList.toggle('support-menu-open');
        trigger.setAttribute('aria-expanded', String(open));
    });
    document.addEventListener('keydown', event => { if (event.key === 'Escape') close(); });
    document.addEventListener('click', event => {
        if (event.target.closest('#chatFloat,.ai-fab') || !event.target.closest('#customerSupport,.ai-widget,.chat-box')) close();
    });
})();
