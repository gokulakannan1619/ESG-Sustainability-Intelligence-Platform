import { useState } from 'react';
import { zodResolver } from '@hookform/resolvers/zod';
import { Leaf } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { useLocation, useNavigate } from 'react-router-dom';
import { z } from 'zod';
import { Button, Card, CardBody } from '@/components/common';
import { useAuth } from '@/hooks/useAuth';
import { ApiClientError } from '@/services/apiClient';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

type LoginValues = z.infer<typeof loginSchema>;
type LoginLocationState = { from?: { pathname?: string } };

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginValues) => {
    setSubmitError(null);
    try {
      await login(values);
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
            <h1 className="text-xl font-semibold text-text-main">Sign in to ESG Intelligence AI</h1>
            <p className="mt-2 text-sm text-text-secondary">
              Use your existing workspace account to continue.
            </p>
          </div>

          <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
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
              Sign in
            </Button>
          </form>
        </CardBody>
      </Card>
    </main>
  );
}
