import './customer-main';
import './customer/account.css';
import type { Bridge, Profile } from './customer/account-panels';
import { customerTreatments } from './customer/treatments';
import { installChunkRecovery, recoverChunkLoadError } from './chunk-recovery';

installChunkRecovery();

// The existing PackageCare adapter remains the sole data/event owner.
window.CustomerTreatments = customerTreatments;

let profile: Profile | undefined;
let implementation: Bridge | undefined;
let pending: Promise<typeof import('./customer/account-panels')> | undefined;
function load(action: (panels: Bridge) => void) {
  void (pending ||= import('./customer/account-panels')).then(module => {
    implementation = module.customerAccount;
    document.getElementById('account-entry-error')?.remove();
    if (profile) implementation.setProfile(profile);
    action(implementation);
  }).catch(error => {
    pending = undefined;
    if (recoverChunkLoadError(error)) return;
    if (document.getElementById('account-entry-error')) return;
    const notice = document.createElement('p');
    notice.id = 'account-entry-error'; notice.setAttribute('role', 'alert');
    notice.textContent = 'Chưa tải được giao diện tài khoản. ';
    const retry = document.createElement('button');
    retry.type = 'button'; retry.textContent = 'Thử tải lại';
    // A failed module URL can remain cached for this document. A fresh page
    // retries it while preserving the account section in the URL and session.
    retry.addEventListener('click', () => location.reload());
    notice.append(retry); document.querySelector('.profile-content')?.prepend(notice);
  });
}
// Existing treatment/reward/review/preference subtrees retain one legacy owner.
window.CustomerAccount = {
  setProfile(user) { profile = user; implementation?.setProfile(user); },
  showSection(section) { if (section === 'edit' || section === 'password') load(panels => panels.showSection(section)); },
  appointments(rows) { load(panels => panels.appointments(rows)); },
  invoices(rows) { load(panels => panels.invoices(rows)); },
  error(section, message) { load(panels => panels.error(section, message)); },
};
