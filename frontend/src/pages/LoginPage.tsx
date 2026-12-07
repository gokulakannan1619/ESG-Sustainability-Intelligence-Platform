import { useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { Leaf } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { useLocation, useNavigate } from 'react-router-dom';
import { z } from 'zod';
import { Button, Card, CardBody } from '@/components/common';
import { useAuth } from '@/hooks/useAuth';
import { ApiClientError, apiClient } from '@/services/apiClient';

const loginSchema = z.object({
  fullName: z.string().optional(),
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

type LoginValues = z.infer<typeof loginSchema>;
type LoginLocationState = { from?: { pathname?: string } };

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [submitError, setSubmitError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginValues) => {
    setSubmitError(null);
    if (mode === 'register') {
      const fullName = values.fullName?.trim() ?? '';
      if (fullName.length < 2) {
        setError('fullName', { message: 'Full name must be at least 2 characters' });
        return;
      }
      if (values.password.length < 8) {
        setError('password', { message: 'Password must be at least 8 characters' });
        return;
      }
    }
    try {
      if (mode === 'register') {
        await apiClient.post('/auth/register', {
          full_name: values.fullName?.trim(),
          email: values.email,
          password: values.password,
        });
      }
      await login({ email: values.email, password: values.password });
      const destination = (location.state as LoginLocationState | null)?.from?.pathname ?? '/';
      navigate(destination, { replace: true });
    } catch (error) {
      setSubmitError(
        error instanceof ApiClientError
          ? error.message
          : 'Unable to sign in. Check your connection and try again.'
      );
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-workspace px-4 py-10">
      <Card className="w-full max-w-md">
        <CardBody className="p-8">
          <div className="mb-7 text-center">
            <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-primary-light text-primary">
              <Leaf className="h-6 w-6" />
            </div>
            <h1 className="text-xl font-semibold text-text-main">
              {mode === 'login' ? 'Sign in to ESG Intelligence AI' : 'Create your ESG workspace account'}
            </h1>
            <p className="mt-2 text-sm text-text-secondary">
              {mode === 'login'
                ? 'Use your existing workspace account to continue.'
                : 'Register an account to access the ESG Sustainability Command Center.'}
            </p>
          </div>

          <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
            {mode === 'register' ? (
              <div>
                <label htmlFor="fullName" className="mb-1.5 block text-sm font-medium text-text-main">
                  Full name
                </label>
                <input
                  id="fullName"
                  type="text"
                  autoComplete="name"
                  {...register('fullName')}
                  className="h-10 w-full rounded-lg border border-border bg-card px-3 text-sm text-text-main outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
                  aria-invalid={Boolean(errors.fullName)}
                  aria-describedby={errors.fullName ? 'fullname-error' : undefined}
                />
                {errors.fullName ? (
                  <p id="fullname-error" className="mt-1 text-xs text-danger">
                    {errors.fullName.message}
                  </p>
                ) : null}
              </div>
            ) : null}
            <div>
              <label htmlFor="email" className="mb-1.5 block text-sm font-medium text-text-main">
                Email address
              </label>
              <input
                id="email"
                type="email"
                autoComplete="username"
                {...register('email')}
                className="h-10 w-full rounded-lg border border-border bg-card px-3 text-sm text-text-main outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
                aria-invalid={Boolean(errors.email)}
                aria-describedby={errors.email ? 'email-error' : undefined}
              />
              {errors.email ? (
                <p id="email-error" className="mt-1 text-xs text-danger">
                  {errors.email.message}
                </p>
              ) : null}
            </div>

            <div>
              <label htmlFor="password" className="mb-1.5 block text-sm font-medium text-text-main">
                Password
              </label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                {...register('password')}
                className="h-10 w-full rounded-lg border border-border bg-card px-3 text-sm text-text-main outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
                aria-invalid={Boolean(errors.password)}
                aria-describedby={errors.password ? 'password-error' : undefined}
              />
              {errors.password ? (
                <p id="password-error" className="mt-1 text-xs text-danger">
                  {errors.password.message}
                </p>
              ) : null}
            </div>

            {submitError ? (
              <p
                role="alert"
                className="rounded-lg border border-danger/20 bg-danger/5 px-3 py-2 text-sm text-danger"
              >
                {submitError}
              </p>
            ) : null}

            <Button type="submit" className="w-full" loading={isSubmitting}>
              {mode === 'login' ? 'Sign in' : 'Create account'}
            </Button>

            <div className="pt-2 text-center text-sm text-text-secondary">
              {mode === 'login' ? (
                <>
                  First time on this deployment?{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setSubmitError(null);
                      setMode('register');
                    }}
                    className="font-medium text-primary hover:underline"
                  >
                    Create an account
                  </button>
                </>
              ) : (
                <>
                  Already have an account?{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setSubmitError(null);
                      setMode('login');
                    }}
                    className="font-medium text-primary hover:underline"
                  >
                    Sign in
                  </button>
                </>
              )}
            </div>
          </form>
        </CardBody>
      </Card>
    </main>
  );
}
