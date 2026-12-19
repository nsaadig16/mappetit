import { useMutation } from "@tanstack/react-query";
import { Link, useLocation } from "react-router-dom";
import { login } from "../auth.ts";
import { ErrorMessage, Field } from "../components.tsx";
import AuthPage from "./AuthPage.tsx";

// Login form. When it works, the session changes and PublicOnly redirects to the dashboard.
export default function Login() {
  const notice = useLocation().state?.notice as string | undefined;
  const mutation = useMutation({
    mutationFn: (form: FormData) => login(String(form.get("username")), String(form.get("password"))),
  });
  return (
    <AuthPage title="Log in">
      {notice && <p className="success" role="status">{notice}</p>}
      <form onSubmit={(e) => { e.preventDefault(); mutation.mutate(new FormData(e.currentTarget)); }}>
        <Field label="Username" name="username" autoComplete="username" required />
        <Field label="Password" name="password" type="password" autoComplete="current-password" required />
        <ErrorMessage error={mutation.error} />
        <button disabled={mutation.isPending}>Log in</button>
      </form>
      <p>No account yet? <Link to="/register">Register</Link></p>
    </AuthPage>
  );
}
