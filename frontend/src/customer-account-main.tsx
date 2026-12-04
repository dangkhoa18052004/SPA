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
  appointments(rows,page) { load(panels => panels.appointments(rows,page)); },
  invoices(rows) { load(panels => panels.invoices(rows)); },
  error(section, message) { load(panels => panels.error(section, message)); },
};

// These counts use the same APIs as the detailed panels and refresh with the page.
const sessionsNode = document.getElementById('accountAvailableSessions');
const offersNode = document.getElementById('accountAvailableOffers');
if (sessionsNode && offersNode) {
  void window.CustomerAuth.restoreAccessToken().then(async token => {
    if (!token) return;
    const load = async (path:string) => {
      const response=await window.CustomerAuth.fetch(path);
      if(!response.ok)throw new Error();
      return response.json();
    };
    const results=await Promise.allSettled([load('/api/packages/my-treatments'),load('/api/loyalty/my-rewards?status=usable&per_page=1')]);
    const treatments=results[0];
    sessionsNode.textContent=treatments.status==='fulfilled' ? `${treatments.value.treatments.reduce((sum:number,t:{status:string;items:{usable:boolean;available_sessions:number}[]}) => sum + (t.status==='cancelled' ? 0 : t.items.filter(i=>i.usable).reduce((n,i)=>n+Number(i.available_sessions),0)),0)} buổi` : 'Xem liệu trình';
    const offers=results[1];offersNode.textContent=offers.status==='fulfilled' ? `${offers.value.total} ưu đãi` : 'Xem ưu đãi';
  }).catch(()=>{sessionsNode.textContent='Xem liệu trình';offersNode.textContent='Xem ưu đãi';});
}
