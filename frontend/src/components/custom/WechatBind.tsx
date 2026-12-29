import { FormEvent, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { API } from '../../lib/api';
import { useAuth } from '../../contexts/AuthContext';

type Match = { id: string; name: string; userId: string; phoneMasked: string };

export default function WechatBind() {
  const location = useLocation();
  const navigate = useNavigate();
  const { login } = useAuth();
  const pendingToken = (location.state as { pendingToken?: string } | null)?.pendingToken || '';
  const [query, setQuery] = useState('');
  const [matches, setMatches] = useState<Match[]>([]);
  const [selected, setSelected] = useState<Match | null>(null);
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [choice, setChoice] = useState<'bind' | 'create' | null>(null);

  async function search(e: FormEvent) {
    e.preventDefault();
    setError('');
    if (!pendingToken) { setError('微信绑定凭证已失效，请重新发起登录'); return; }
    setBusy(true);
    try {
      const response = await fetch(API.AUTH.WECHAT_SEARCH, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pendingToken, query }) });
      const data = await response.json() as { success: boolean; data?: Match[]; detail?: string };
      if (!response.ok || !data.success) throw new Error(data.detail || '搜索失败');
      setMatches(data.data || []);
      setSelected(null);
      if (!data.data?.length) setError('未找到匹配账号，请更换搜索内容');
    } catch (reason) { setError(reason instanceof Error ? reason.message : '搜索失败'); }
    finally { setBusy(false); }
  }

  async function bind(e: FormEvent) {
    e.preventDefault();
    if (!selected || !pendingToken) return;
    setBusy(true);
    setError('');
    try {
      const response = await fetch(API.AUTH.WECHAT_BIND, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pendingToken, userId: selected.userId, password }) });
      const data = await response.json() as { success: boolean; token?: string; detail?: string; user?: { name: string } };
      if (!response.ok || !data.success || !data.token) throw new Error(data.detail || '绑定失败');
      login(data.token);
      localStorage.setItem('userName', data.user?.name || '');
      toast.success('微信账号绑定成功');
      navigate('/dashboard', { replace: true });
    } catch (reason) { setError(reason instanceof Error ? reason.message : '绑定失败'); }
    finally { setBusy(false); }
  }

  return (
    <main className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center p-4">
      <section className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl sm:p-8">
        <h1 className="mb-2 text-center text-xl font-bold">微信账号关联</h1>
        {!choice && <>
          <p className="mb-5 text-center text-sm text-muted-foreground">首次使用微信登录，请选择账号关联方式。</p>
          <div className="space-y-3">
            <button type="button" onClick={() => setChoice('bind')} className="w-full rounded-xl bg-primary py-3 font-semibold text-primary-foreground">绑定已有账号</button>
            <button type="button" onClick={() => setChoice('create')} className="w-full rounded-xl border border-border py-3 font-semibold text-foreground">创建新账号</button>
          </div>
        </>}
        {choice === 'bind' && <>
        <p className="mb-5 text-center text-sm text-muted-foreground">搜索学号/工号、姓名或手机号，再验证密码完成绑定。</p>
        <form onSubmit={search} className="flex gap-2">
          <input value={query} onChange={(event) => setQuery(event.target.value)} required placeholder="学号/工号、姓名或手机号" className="min-w-0 flex-1 rounded-xl border border-border px-3 py-2.5" />
          <button disabled={busy} className="rounded-xl bg-primary px-4 text-sm font-semibold text-primary-foreground disabled:opacity-50">搜索</button>
        </form>
        {matches.length > 0 && <div className="mt-4 space-y-2">{matches.map((match) => <button type="button" key={match.id} onClick={() => setSelected(match)} className={`w-full rounded-xl border p-3 text-left text-sm ${selected?.id === match.id ? 'border-primary bg-primary/5' : 'border-border'}`}><span className="font-semibold">{match.name}</span><span className="ml-2 text-muted-foreground">{match.userId}</span><span className="mt-1 block text-xs text-muted-foreground">手机号：{match.phoneMasked}</span></button>)}</div>}
        {selected && <form onSubmit={bind} className="mt-4 space-y-3"><label className="block text-sm font-medium">验证账号密码<input type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} className="mt-1 w-full rounded-xl border border-border px-3 py-2.5" /></label><button disabled={busy} className="w-full rounded-xl bg-primary py-3 font-semibold text-primary-foreground disabled:opacity-50">{busy ? '处理中…' : '验证并绑定微信'}</button></form>}
        {error && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        <button type="button" onClick={() => { setChoice(null); setSelected(null); setMatches([]); setError(''); }} className="mt-4 w-full text-sm text-muted-foreground hover:text-foreground">返回选择</button>
        </>}
        {choice === 'create' && <>
          <p className="mb-5 text-center text-sm text-muted-foreground">将进入普通用户注册流程，注册成功后自动绑定当前微信。</p>
          <Link to="/signup" state={{ wechatPendingToken: pendingToken }} className="block w-full rounded-xl bg-primary py-3 text-center font-semibold text-primary-foreground">继续注册</Link>
          <button type="button" onClick={() => setChoice(null)} className="mt-4 w-full text-sm text-muted-foreground hover:text-foreground">返回选择</button>
        </>}
      </section>
    </main>
  );
}
