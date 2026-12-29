import { useState, useEffect } from 'react';
import { Scale, Lock, Mail, UserCheck, KeyRound, AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import {
  authLogin,
  authRegister,
  authForgotPassword,
  authVerifyResetCode,
  authResetPassword,
  setSessionToken,
} from '../services/adminApi';

export default function AuthModal({ onAuthenticated }) {
  const [mode, setMode] = useState('login'); // 'login' | 'register' | 'forgot'
  const [forgotStep, setForgotStep] = useState('email'); // 'email' | 'code' | 'new_password' | 'done'
  const [code, setCode] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [resetCodeInput, setResetCodeInput] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [devResetCode, setDevResetCode] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [progress, setProgress] = useState(0);

  const switchMode = (next) => {
    setMode(next);
    setError('');
    setMessage('');
    if (next === 'forgot') {
      setForgotStep('email');
      setResetCodeInput('');
      setNewPassword('');
      setConfirmPassword('');
      setDevResetCode('');
      setProgress(0);
    }
  };

  useEffect(() => {
    if (mode !== 'forgot' || forgotStep !== 'done') return undefined;
    setProgress(0);
    const start = Date.now();
    const duration = 3000;
    const tick = setInterval(() => {
      const pct = Math.min(100, ((Date.now() - start) / duration) * 100);
      setProgress(pct);
    }, 50);
    const timer = setTimeout(() => {
      setForgotStep('email');
      setResetCodeInput('');
      setNewPassword('');
      setConfirmPassword('');
      setDevResetCode('');
      setMessage('');
      setMode('login');
    }, duration);
    return () => {
      clearInterval(tick);
      clearTimeout(timer);
    };
  }, [mode, forgotStep]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    setMessage('');
    try {
      const res = await authLogin({ email: email.trim(), password });
      setSessionToken(res.session_token);
      setPassword('');
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message || 'Email hoặc mật khẩu không đúng.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    setMessage('');
    try {
      await authRegister({ code: code.trim(), email: email.trim(), password });
      setPassword('');
      setMessage('Đăng ký thành công. Bạn có thể đăng nhập ngay.');
      setMode('login');
    } catch (err) {
      setError(err.message || 'Không thể đăng ký với thông tin đã cung cấp.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgotSend = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    setMessage('');
    setDevResetCode('');
    try {
      const res = await authForgotPassword({ email: email.trim() });
      setMessage(res.message || 'Nếu tài khoản hợp lệ, mã đặt lại đã được tạo.');
      if (res.dev_mode === true && res.reset_code) {
        setDevResetCode(res.reset_code);
      }
      setForgotStep('code');
    } catch (err) {
      setError(err.message || 'Không thể gửi yêu cầu đặt lại mật khẩu.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyCode = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      await authVerifyResetCode({ email: email.trim(), code: resetCodeInput.trim() });
      setMessage('');
      setForgotStep('new_password');
    } catch (err) {
      setError(err.message || 'Mã đặt lại không hợp lệ hoặc đã hết hạn.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    setError('');
    if (newPassword !== confirmPassword) {
      setError('Hai mật khẩu không khớp.');
      return;
    }
    setSubmitting(true);
    try {
      await authResetPassword({
        email: email.trim(),
        code: resetCodeInput.trim(),
        new_password: newPassword,
      });
      setDevResetCode('');
      setMessage('Đổi mật khẩu thành công. Đang quay về trang đăng nhập...');
      setForgotStep('done');
    } catch (err) {
      setError(err.message || 'Mã đặt lại không hợp lệ hoặc đã hết hạn.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="animate-modal-pop w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="mb-5 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-900 text-white">
            <Scale className="h-5 w-5" />
          </div>
          <h1 className="text-lg font-bold text-slate-900">Administrator Page</h1>
        </div>

        <div className="relative mb-4 grid grid-cols-3 rounded-xl bg-slate-100 p-1 text-xs font-medium">
          <span
            aria-hidden="true"
            className="pointer-events-none absolute top-1 bottom-1 left-1 w-[calc((100%-0.5rem)/3)] rounded-lg bg-white shadow-sm transition-transform duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
            style={{
              transform: `translateX(${mode === 'login' ? 0 : mode === 'register' ? 100 : 200}%)`,
            }}
          />
          {[
            ['login', 'Đăng nhập'],
            ['register', 'Đăng ký'],
            ['forgot', 'Quên mật khẩu'],
          ].map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => switchMode(id)}
              className={`relative z-10 rounded-lg py-1.5 transition-colors motion-reduce:transition-none ${
                mode === id ? 'text-indigo-900' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {error && (
          <div className="animate-shake mb-3 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {message && (
          <div className="mb-3 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{message}</span>
          </div>
        )}

        {mode === 'login' && (
          <form onSubmit={handleLogin} className="animate-fade-rise space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Email công ty</label>
              <div className="relative">
                <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="ten@congty.com"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Mật khẩu</label>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Nhập mật khẩu"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-900 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Đăng nhập
            </button>
          </form>
        )}

        {mode === 'register' && (
          <form onSubmit={handleRegister} className="animate-fade-rise space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Mã nhân viên</label>
              <div className="relative">
                <UserCheck className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="Ví dụ: NV-001"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Email công ty</label>
              <div className="relative">
                <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="ten@congty.com"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Mật khẩu (tối thiểu 8 ký tự)</label>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Tạo mật khẩu"
                  className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-900 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Đăng ký
            </button>
          </form>
        )}

        {mode === 'forgot' && (forgotStep === 'email' || forgotStep === 'code') && (
          <div className="animate-slide-right space-y-3">
            <form onSubmit={handleForgotSend} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Email công ty</label>
                <div className="relative">
                  <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="ten@congty.com"
                    className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-900 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Gửi yêu cầu đặt lại mật khẩu
              </button>
            </form>

            {forgotStep === 'code' && (
              <form onSubmit={handleVerifyCode} className="space-y-3 border-t border-slate-200 pt-3">
                {devResetCode && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    Mã thử nghiệm (chế độ dev): <strong className="font-mono">{devResetCode}</strong>
                  </div>
                )}
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Mã đặt lại</label>
                  <div className="relative">
                    <KeyRound className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="text"
                      required
                      value={resetCodeInput}
                      onChange={(e) => setResetCodeInput(e.target.value)}
                      placeholder="Nhập mã 8 ký tự"
                      className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={submitting}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-700 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
                >
                  {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                  Xác nhận mã
                </button>
              </form>
            )}
          </div>
        )}

        {mode === 'forgot' && forgotStep === 'new_password' && (
          <form onSubmit={handleResetPassword} className="animate-slide-right space-y-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Mật khẩu mới (tối thiểu 8 ký tự)</label>
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Nhập lại mật khẩu</label>
              <input
                type="password"
                required
                minLength={8}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-900 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Đặt lại mật khẩu
            </button>
          </form>
        )}

        {mode === 'forgot' && forgotStep === 'done' && (
          <div className="animate-fade-rise space-y-3 py-2">
            <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-emerald-500 transition-all duration-75"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-center text-xs text-slate-500">Tự động chuyển về trang đăng nhập sau 3 giây...</p>
          </div>
        )}
      </div>
    </div>
  );
}
