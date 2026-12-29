import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { API } from '../../lib/api';

declare global {
  interface Window {
    WxLogin?: new (options: {
      self_redirect: boolean;
      id: string;
      appid: string;
      scope: string;
      redirect_uri: string;
      state: string;
      style: string;
    }) => unknown;
  }
}

type WechatConfig = { enabled: boolean; appId?: string; redirectUri?: string; state?: string };

function WechatMark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" className="h-5 w-5 fill-current">
      <path d="M12.1 4C5.7 4 .5 8.2.5 13.4c0 2.9 1.7 5.5 4.3 7.2l-1.1 3.5 4.2-2.1c1.3.4 2.7.7 4.2.7h.5a8.8 8.8 0 0 1-.4-2.6c0-5 4.8-9.1 10.8-9.1h.7C22.6 7 17.8 4 12.1 4Zm-4.2 7.1a1.4 1.4 0 1 1 0-2.8 1.4 1.4 0 0 1 0 2.8Zm8.4 0a1.4 1.4 0 1 1 0-2.8 1.4 1.4 0 0 1 0 2.8Z" />
      <path d="M31.5 20.1c0-4.3-4.4-7.8-9.8-7.8s-9.8 3.5-9.8 7.8 4.4 7.8 9.8 7.8c1.2 0 2.4-.2 3.5-.6l3.5 1.8-.9-3c2.3-1.4 3.7-3.6 3.7-6Zm-13.1-1.2a1.2 1.2 0 1 1 0-2.4 1.2 1.2 0 0 1 0 2.4Zm6.6 0a1.2 1.2 0 1 1 0-2.4 1.2 1.2 0 0 1 0 2.4Z" />
    </svg>
  );
}

export default function WechatLogin() {
  const [open, setOpen] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [starting, setStarting] = useState(false);

  async function startLogin() {
    if (
      sessionStorage.getItem('wechatForceQrFallback') === '1' ||
      sessionStorage.getItem('wechatOAuthProvider') === 'official_account'
    ) {
      sessionStorage.removeItem('wechatForceQrFallback');
      sessionStorage.removeItem('wechatOAuthProvider');
      setOpen(true);
      return;
    }
    const userAgent = navigator.userAgent;
    const isMobileWechat = /MicroMessenger/i.test(userAgent) && /Android|iPhone|iPad|iPod|Mobile/i.test(userAgent);
    if (isMobileWechat) {
      setStarting(true);
      try {
        const response = await fetch(API.AUTH.WECHAT_OFFICIAL_ACCOUNT_AUTHORIZE);
        const result = await response.json() as { success?: boolean; state?: string; authorizeUrl?: string; detail?: string };
        if (!response.ok || !result.success || !result.state || !result.authorizeUrl) {
          throw new Error(result.detail || '微信公众号登录暂不可用');
        }
        sessionStorage.setItem('wechatOAuthState', result.state);
        sessionStorage.setItem('wechatOAuthProvider', 'official_account');
        window.location.assign(result.authorizeUrl);
      } catch {
        setStarting(false);
        setOpen(true);
      }
      return;
    }
    setOpen(true);
  }

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    let mountFrame: number | null = null;
    const initialize = async () => {
      setLoading(true);
      setError('');
      try {
        const response = await fetch(API.AUTH.WECHAT_CONFIG);
        const config = await response.json() as WechatConfig;
        if (!response.ok) throw new Error('微信登录配置读取失败');
        if (cancelled) return;
        setEnabled(config.enabled);
        if (!config.enabled || !config.appId || !config.redirectUri || !config.state) return;
        sessionStorage.setItem('wechatOAuthState', config.state);
        sessionStorage.setItem('wechatOAuthProvider', 'website');

        const mount = () => {
          if (!window.WxLogin || cancelled) return;
          const container = document.getElementById('wechat-login-qr');
          if (!container) return;
          container.replaceChildren();
          new window.WxLogin({
            self_redirect: false,
            id: 'wechat-login-qr',
            appid: config.appId!,
            scope: 'snsapi_login',
            // wxLogin.js inserts this value directly into its iframe URL, so encode it here.
            redirect_uri: encodeURIComponent(config.redirectUri!),
            state: config.state!,
            style: 'black',
            // wxLogin enables quick login by default; only fast_login: 0 disables it.
          });
        };
        const mountWhenVisible = () => {
          if (cancelled) return;
          // Let React reveal the QR container before wxLogin starts its client handshake.
          mountFrame = window.requestAnimationFrame(mount);
        };
        if (window.WxLogin) mountWhenVisible();
        else {
          const script = document.createElement('script');
          script.src = 'https://res.wx.qq.com/connect/zh_CN/htmledition/js/wxLogin.js';
          script.async = true;
          script.onload = mountWhenVisible;
          script.onerror = () => setError('微信登录组件加载失败');
          document.head.appendChild(script);
        }
      } catch (reason) {
        if (!cancelled) setError(reason instanceof Error ? reason.message : '暂时无法加载微信登录');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void initialize();
    return () => {
      cancelled = true;
      if (mountFrame !== null) window.cancelAnimationFrame(mountFrame);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') setOpen(false); };
    window.addEventListener('keydown', closeOnEscape);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener('keydown', closeOnEscape);
    };
  }, [open]);

  return (
    <>
      <button type="button" onClick={() => void startLogin()} disabled={starting} className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-[#07c160]/30 bg-white px-4 py-3 font-semibold text-[#079b50] transition hover:bg-[#07c160]/5 disabled:opacity-60">
        <WechatMark />{starting ? '正在打开微信登录…' : '微信登录'}
      </button>

      {open && (
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 p-3 sm:p-5" onMouseDown={(event) => { if (event.target === event.currentTarget) setOpen(false); }}>
          <section role="dialog" aria-modal="true" aria-labelledby="wechat-dialog-title" className="relative max-h-[calc(100dvh-1.5rem)] w-full max-w-sm overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl sm:max-h-[calc(100dvh-2.5rem)] sm:p-6">
            <button type="button" aria-label="关闭微信登录二维码" onClick={() => setOpen(false)} className="absolute right-3 top-3 rounded-full p-2 text-muted-foreground hover:bg-muted hover:text-foreground"><X className="h-5 w-5" /></button>
            <h2 id="wechat-dialog-title" className="mb-1 text-center text-lg font-bold">微信登录</h2>
            {loading && <div className="flex min-h-[280px] items-center justify-center text-sm text-muted-foreground">正在加载二维码…</div>}
            {!loading && !enabled && <p className="py-10 text-center text-sm text-muted-foreground">微信登录待配置 AppID、AppSecret 和回调地址</p>}
            <div className={`mx-auto min-h-[280px] w-full max-w-[300px] items-center justify-center overflow-x-auto ${enabled && !loading ? 'flex' : 'hidden'}`}><div id="wechat-login-qr" className="min-h-[280px] w-[300px] shrink-0" /></div>
            {error && <p className="mt-2 text-center text-sm text-red-600">{error}</p>}
          </section>
        </div>
      )}
    </>
  );
}
