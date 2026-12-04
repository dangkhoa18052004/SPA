import { normalizeText, translator, type Language, type Translations } from './language-core';

declare global {
  interface Window {
    CustomerLanguage?: {
      get: () => Language;
      set: (language: string) => Promise<void>;
      refresh: () => void;
      t: (source: string) => string;
      ready: Promise<void>;
    };
  }
}

const ignored = 'script,style,noscript,[contenteditable="true"],[translate="no"],[data-no-translate],#currentLang,.profile-email-part,#userName,#userEmail,#infoName,#infoEmail,#infoPhone,#infoAddress';
const attributes = ['placeholder', 'title', 'aria-label', 'aria-valuetext', 'alt'];
const textSources = new WeakMap<Text, {source: string; rendered: string}>();
const attributeSources = new WeakMap<Element, Map<string, {source: string; rendered: string}>>();
let language: Language = localStorage.getItem('spa_lang') === 'en' ? 'en' : 'vi';
let messages: Translations = {};
let translate = translator(messages);
let loading: Promise<void> | undefined;
let timer: number | undefined;
const pending = new Set<Node>();
let observer: MutationObserver;

function textNode(node: Text) {
  const parent = node.parentElement;
  if (!parent || parent.closest(ignored + ',textarea') || !normalizeText(node.data)) return;
  let record = textSources.get(node);
  if (!record || node.data !== record.rendered) record = {source: node.data, rendered: node.data};
  const explicit = parent.childNodes.length === 1 ? parent.getAttribute(`data-lang-${language}`) : null;
  const rendered = explicit ?? translate(record.source, language);
  if (node.data !== rendered) node.data = rendered;
  record.rendered = rendered;
  textSources.set(node, record);
}

function elementAttributes(element: Element) {
  if (element.closest(ignored)) return;
  // An option without an explicit value inherits its translated label as its
  // business value. Freeze the original value before changing the label.
  if (element instanceof HTMLOptionElement && !element.hasAttribute('value')) element.value = element.textContent || '';
  const records = attributeSources.get(element) || new Map();
  for (const attribute of attributes) {
    const current = element.getAttribute(attribute);
    if (current === null) { records.delete(attribute); continue; }
    let record = records.get(attribute);
    if (!record || current !== record.rendered) record = {source: current, rendered: current};
    const explicit = attribute === 'placeholder' ? element.getAttribute(`data-lang-${language}-placeholder`) : null;
    const rendered = explicit ?? translate(record.source, language);
    if (current !== rendered) element.setAttribute(attribute, rendered);
    record.rendered = rendered;
    records.set(attribute, record);
  }
  attributeSources.set(element, records);
}

function walk(root: Node) {
  if (!root.isConnected) return;
  if (root.nodeType === Node.TEXT_NODE) { textNode(root as Text); return; }
  if (root instanceof Element) elementAttributes(root);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
    acceptNode(node) { return node instanceof Element && node.matches(ignored) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT; },
  });
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node instanceof Text) textNode(node);
    else if (node instanceof Element) elementAttributes(node);
  }
}

function refresh() {
  if (!observer) return;
  observer.disconnect();
  try {
    for (const root of pending.size ? pending : [document.documentElement]) walk(root);
    pending.clear();
    document.documentElement.lang = language;
    document.querySelectorAll<HTMLSelectElement>('[data-customer-language]').forEach(select => { select.value = language; });
    const label = document.getElementById('currentLang');
    if (label) label.textContent = language.toUpperCase();
    document.querySelectorAll<HTMLIFrameElement>('iframe[src*="google.com/maps"]').forEach(frame => {
      const url = new URL(frame.src);
      if (url.searchParams.get('hl') !== language) { url.searchParams.set('hl',language); frame.src = url.href; }
    });
  } finally {
    observer.observe(document.documentElement, {subtree:true, childList:true, characterData:true, attributes:true, attributeFilter:attributes});
  }
}

function schedule(root: Node) {
  pending.add(root);
  if (timer !== undefined) return;
  timer = window.setTimeout(() => { timer = undefined; refresh(); }, 0);
}

function showFailure() {
  if (document.getElementById('customer-language-error')) return;
  const notice = document.createElement('div');
  notice.id = 'customer-language-error'; notice.setAttribute('role','status');
  notice.setAttribute('translate','no'); notice.className = 'customer-language-error';
  notice.append('Some content could not be translated. ');
  const retry = document.createElement('button'); retry.type = 'button'; retry.textContent = 'Retry';
  retry.addEventListener('click', () => { loading = undefined; notice.remove(); void setLanguage(language); });
  notice.append(retry); document.body.append(notice);
}

async function loadMessages() {
  if (loading) return loading;
  loading = (async () => {
    const response = await fetch('/static/locales/en.json', {headers:{Accept:'application/json'}});
    if (!response.ok) throw Error('Translations unavailable');
    messages = await response.json(); translate = translator(messages);
    pending.clear(); refresh();
    window.dispatchEvent(new CustomEvent('spa:languagechange', {detail:language}));
    // The server selects public catalog fields. Never submit DOM/account/form data.
    const catalog = await fetch('/api/customer-language/en', {headers:{Accept:'application/json'}});
    if (!catalog.ok) throw Error('Catalog translations unavailable');
    const data = await catalog.json();
    messages = {...messages, ...data.translations}; translate = translator(messages);
    pending.clear(); refresh();
    window.dispatchEvent(new CustomEvent('spa:languagechange', {detail:language}));
    if (!data.complete) throw Error('Catalog translations incomplete');
  })().catch(() => { if (language === 'en') showFailure(); });
  return loading;
}

async function setLanguage(value: string) {
  language = value === 'en' ? 'en' : 'vi';
  localStorage.setItem('spa_lang', language);
  document.getElementById('customer-language-error')?.remove();
  pending.clear(); refresh();
  window.dispatchEvent(new CustomEvent('spa:languagechange', {detail:language}));
  if (language === 'en') await loadMessages();
}

function addLanguageControl() {
  if (document.getElementById('langBtn') || document.querySelector('[data-customer-language]')) return;
  const host = document.querySelector('.booking-header') || document.querySelector('.auth-form-container');
  if (!host) return;
  const label = document.createElement('label'); label.className = 'customer-language-control';
  const select = document.createElement('select'); select.dataset.customerLanguage = ''; select.setAttribute('aria-label','Ngôn ngữ');
  for (const [value, name] of [['vi','Tiếng Việt'],['en','English']]) {
    const option = new Option(name,value); option.setAttribute('translate','no'); select.append(option);
  }
  select.value = language;
  select.addEventListener('change', () => { void setLanguage(select.value); });
  label.append(select);
  if (host.matches('.booking-header')) host.append(label); else host.prepend(label);
}

export function startCustomerLanguage() {
  if (window.CustomerLanguage) return;
  observer = new MutationObserver(records => {
    for (const record of records) {
      if (record.type === 'childList') record.addedNodes.forEach(schedule);
      else schedule(record.target);
    }
  });
  addLanguageControl();
  window.CustomerLanguage = {get:() => language, set:setLanguage, refresh:() => { pending.clear(); refresh(); }, t:source => translate(source, language), ready:Promise.resolve()};
  window.CustomerLanguage.ready = setLanguage(language);
}

startCustomerLanguage();
