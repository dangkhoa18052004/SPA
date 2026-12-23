(function() {
    'use strict';

    const ACCESS_TOKEN_KEY = 'access_token';
    const USER_INFO_KEY = 'user_info';
    const LOGOUT_KEY = 'customer_logged_out';
    let generation = 0;
    const isLoggedOut = () => !!localStorage.getItem(LOGOUT_KEY);
    let restorePromise = null;
    // The server said there is no session: guests make one restore call per page, not one per caller.
    let noSession = false;

    function getAccessToken() {
        return localStorage.getItem(ACCESS_TOKEN_KEY);
    }

    // Used only to scope local UI caches; API authorization stays on the server.
    function getCustomerId() {
        if (isLoggedOut()) return null;
        try {
            const payload = getAccessToken().split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
            const claims = JSON.parse(atob(payload));
            if (!/^customer:\d+$/.test(claims.sub) || !(claims.exp * 1000 > Date.now())) return null;
            return claims.sub;
        } catch (_) { return null; }
    }

    function setAccessToken(token) {
        if (token) {
            localStorage.setItem(ACCESS_TOKEN_KEY, token);
        } else {
            localStorage.removeItem(ACCESS_TOKEN_KEY);
        }
    }

    function storeLogin(result) {
        generation++;
        localStorage.removeItem('binspa_skin_recommendations');
        try { sessionStorage.removeItem('binspa_health_note'); } catch (_) {}
        localStorage.removeItem(LOGOUT_KEY);
        noSession = false;
        setAccessToken(result && result.access_token);
        if (result && result.user) {
            localStorage.setItem(USER_INFO_KEY, JSON.stringify(result.user));
        }
    }

    function clearLocalSession() {
        generation++;
        localStorage.removeItem(ACCESS_TOKEN_KEY);
        localStorage.removeItem(USER_INFO_KEY);
        localStorage.removeItem('binspa_skin_recommendations');
        try { sessionStorage.removeItem('binspa_health_note'); } catch (_) {}
        window.dispatchEvent?.(new Event('customer-session-cleared'));
    }

    async function restoreAccessToken(force = false) {
        if (isLoggedOut()) return null;
        if (!force) {
            const currentToken = getAccessToken();
            if (currentToken) return currentToken;
            if (noSession) return null;
        }

        if (restorePromise) return restorePromise;

        const ticket = generation;
        restorePromise = (async function() {
            try {
                const response = await window.fetch('/api/auth/restore-session', {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'Accept': 'application/json'
                    }
                });

                if (ticket !== generation || isLoggedOut()) return null;
                if (!response.ok) {
                    noSession = true;
                    clearLocalSession();
                    return null;
                }

                const data = await response.json();
                if (ticket !== generation || isLoggedOut()) return null;
                if (!data.success || !data.access_token) {
                    noSession = true;
                    clearLocalSession();
                    return null;
                }

                noSession = false;
                setAccessToken(data.access_token);
                return data.access_token;
            } catch (error) {
                console.error('Unable to restore login session:', error);
                return null;
            } finally {
                restorePromise = null;
            }
        })();

        return restorePromise;
    }

    function withAuthorization(options, token) {
        const requestOptions = Object.assign({}, options || {});
        const headers = new Headers(requestOptions.headers || {});
        if (token) headers.set('Authorization', `Bearer ${token}`);
        requestOptions.headers = headers;
        requestOptions.credentials = requestOptions.credentials || 'same-origin';
        return requestOptions;
    }

    async function isAuthFailure(response, data) {
        if (![401, 403, 422].includes(response.status)) return false;
        // Flask-JWT-Extended uses {msg: ...} for malformed JWTs. A business
        // validation response must not clear a session or retry a mutation.
        try {
            const body = data || await response.clone().json();
            if (body?.code === 'session_expired') return true;
            if (response.status === 401) return !(body?.success === false && typeof body.message === 'string' && !body.msg);
            return typeof body?.msg === 'string' && body.success !== false &&
                !body.message && !body.errors && /^(?:Not enough segments|Signature verification failed|Token has expired|Invalid (?:header|payload|crypto|signature|subject)|Subject must be|The specified alg|Algorithm not supported|Only [\w ]+ tokens are allowed|Missing [\w -]+ Header|Bad [\w -]+ header)/i.test(body.msg);
        } catch (_) { return response.status === 401; }
    }

    async function authenticatedFetch(input, options) {
        let token = isLoggedOut() ? null : getAccessToken();
        if (!token && !isLoggedOut()) token = await restoreAccessToken();
        const ticket = generation;

        let response = await window.fetch(input, withAuthorization(options, token));
        if (ticket !== generation) throw new Error('Phiên đăng nhập đã thay đổi.');
        if (!await isAuthFailure(response)) return response;

        // The access token may have expired. The HTTP-only Flask session lasts
        // longer and can safely issue a replacement token, then retry once.
        setAccessToken(null);
        token = await restoreAccessToken(true);
        if (!token) return response;

        response = await window.fetch(input, withAuthorization(options, token));
        return response;
    }

    function safeRedirectPath(value) {
        const path=String(value || '/');
        if(!path.startsWith('/')||path.startsWith('//')||/[\\\x00-\x1f]/.test(path))return '/';
        const target=new URL(path,window.location.origin);
        return target.origin===window.location.origin && !target.pathname.startsWith('/auth/') ? target.pathname+target.search+target.hash:'/';
    }
    function loginUrl(redirectPath) {
        const redirect = redirectPath || `${window.location.pathname}${window.location.search}${window.location.hash}`;
        return `/auth/login?redirect=${encodeURIComponent(safeRedirectPath(redirect))}`;
    }

    function redirectToLogin(message, redirectPath) {
        clearLocalSession();
        if (message) sessionStorage.setItem('auth_notice', message);
        window.location.href = loginUrl(redirectPath);
    }

    async function logout() {
        localStorage.setItem(LOGOUT_KEY, String(Date.now()));
        clearLocalSession();
        noSession = true;
        window.dispatchEvent(new Event('customer-logout'));
        const controller = new AbortController();
        const timer = window.setTimeout(() => controller.abort(), 5000);
        try {
            await window.fetch('/api/auth/logout', {method:'POST', credentials:'same-origin',
                headers: {'Content-Type':'application/json'}, body: JSON.stringify({scope:'customer'}), signal:controller.signal});
        } catch (_) { /* The persistent local marker prevents cookie restoration while offline. */ }
        finally { window.clearTimeout(timer); window.location.replace('/'); }
    }
    window.addEventListener?.('storage', event => {
        if (event.key === LOGOUT_KEY && event.newValue) {
            clearLocalSession(); noSession = true;
            window.location.reload();
        }
    });
    window.addEventListener?.('pageshow', event => {
        if (event.persisted && isLoggedOut()) window.location.reload();
    });

    window.CustomerAuth = {
        fetch: authenticatedFetch,
        getAccessToken,
        getCustomerId,
        restoreAccessToken,
        storeLogin,
        clearLocalSession,
        redirectToLogin,
        safeRedirectPath,
        isAuthFailure
        , logout, isLoggedOut, generation: () => generation
    };
})();
