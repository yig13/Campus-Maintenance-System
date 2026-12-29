import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { toast } from 'sonner';
import { API } from '../../lib/api';
import WechatLogin from './WechatLogin';

export default function Login() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [userId, setUserId] = useState(() => localStorage.getItem('rememberedUserId') || '');
  const [rememberUserId, setRememberUserId] = useState(() => Boolean(localStorage.getItem('rememberedUserId')));
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const handledWechatCallback = useRef<string | null>(null);

  useEffect(() => {
    if (isAuthenticated === true) {
      navigate('/dashboard', { replace: true });
    }
  }, [isAuthenticated, navigate]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const code = params.get('code');
    const state = params.get('state');
    if (!code || !state) return;
    const callbackKey = `${code}:${state}`;
    if (handledWechatCallback.current === callbackKey) return;
    handledWechatCallback.current = callbackKey;
    const oauthProvider = sessionStorage.getItem('wechatOAuthProvider');
    const expectedState = sessionStorage.getItem('wechatOAuthState');
    sessionStorage.removeItem('wechatOAuthState');
    if (!expectedState || state !== expectedState) {
      if (oauthProvider === 'official_account') sessionStorage.setItem('wechatForceQrFallback', '1');
      sessionStorage.removeItem('wechatOAuthProvider');
      setError('微信登录状态校验失败，请重新发起登录');
      window.history.replaceState({}, '', window.location.pathname + window.location.hash);
      return;
    }
    window.history.replaceState({}, '', window.location.pathname + window.location.hash);
    setLoading(true);
    void fetch(API.AUTH.WECHAT_EXCHANGE, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code, state }),
    }).then(async (response) => {
      const data = await response.json() as { success: boolean; status?: string; token?: string; user?: { name: string }; pendingToken?: string; detail?: string };
      if (!response.ok || !data.success) throw new Error(data.detail || '微信登录失败');
      sessionStorage.removeItem('wechatOAuthProvider');
      if (data.status === 'unbound' && data.pendingToken) {
        navigate('/wechat/bind', { replace: true, state: { pendingToken: data.pendingToken } });
        return;
      }
      if (data.token) {
        login(data.token);
        localStorage.setItem('userName', data.user?.name || '');
        navigate('/dashboard', { replace: true });
      }
    }).catch((reason: unknown) => {
      if (oauthProvider === 'official_account') {
        sessionStorage.setItem('wechatForceQrFallback', '1');
        sessionStorage.removeItem('wechatOAuthProvider');
      }
      setError(reason instanceof Error ? reason.message : '微信登录失败');
    }).finally(() => setLoading(false));
  }, [location.search, login, navigate]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    if (!userId.trim() || !password) {
      setError('请填写学号/工号和密码');
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(API.AUTH.LOGIN, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ userId: userId.trim(), password }),
      });
      const data = await res.json() as { status: string; token: string; user?: { name: string; role: string }; message?: string; detail?: string };
      if (data.status === 'success' && data.token) {
        if (rememberUserId) {
          localStorage.setItem('rememberedUserId', userId.trim());
        } else {
          localStorage.removeItem('rememberedUserId');
        }
        login(data.token);
        localStorage.setItem('userName', data.user?.name || '');
        toast.success('登录成功');
        navigate('/dashboard', { replace: true });
      } else {
        setError(data.detail || data.message || '学号/工号或密码错误');
      }
    } catch {
      setError('网络错误，请稍后重试');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="bg-white rounded-2xl shadow-xl p-8">
          <div className="flex flex-col items-center mb-8">
            <div className="w-16 h-16 bg-primary rounded-2xl flex items-center justify-center mb-4">
              <img src="/app-logo.png" alt="通航后勤报修" className="h-16 w-16 rounded-2xl object-cover" />
            </div>
            <h1 className="text-2xl font-bold text-foreground">通航后勤报修</h1>
          </div>

          <form id="login-form" name="login" method="post" action={API.AUTH.LOGIN} onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-foreground mb-1">学号/工号</label>
              <input
                type="text"
                name="username"
                autoComplete="username"
                required
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                placeholder="请输入学号/工号"
                className="w-full px-4 py-3 rounded-xl border border-border bg-background text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-foreground mb-1">密码</label>
              <div>
                <input
                  type="password"
                  name="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="请输入密码"
                  className="w-full px-4 py-3 rounded-xl border border-border bg-background text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition"
                />
              </div>
            </div>

            <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-muted-foreground">
              <input
                type="checkbox"
                checked={rememberUserId}
                onChange={(e) => setRememberUserId(e.target.checked)}
                className="h-4 w-4 rounded border-border accent-primary"
              />
              记住账号（学工号）
            </label>

            {error && (
              <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-primary text-primary-foreground rounded-xl font-semibold hover:opacity-90 transition disabled:opacity-50 disabled:cursor-not-allowed min-h-[44px]"
            >
              {loading ? '登录中...' : '登录'}
            </button>
          </form>

          <WechatLogin />

          <p className="text-center text-sm text-muted-foreground mt-6">
            还没有账户？{' '}
            <Link to="/signup" className="text-primary font-medium hover:underline">
              立即注册
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
