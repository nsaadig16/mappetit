import { useMutation } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { publicApi } from "../api.ts";
import { ErrorMessage, Field, NewPasswordField, NewUsernameField } from "../components.tsx";
import AuthPage from "./AuthPage.tsx";

// Creates an account and sends the user to the login.
export default function Register() {
  const navigate = useNavigate();
  const mutation = useMutation({
    mutationFn: (form: FormData) =>
      publicApi.post("/auth/register", {
        username: form.get("username"),
        email: form.get("email") || null,
        password: form.get("password"),
      }),
    onSuccess: () => navigate("/login", { state: { notice: "Account created. You can log in now." } }),
  });
  return (
    <AuthPage title="Create account">
      <form onSubmit={(e) => { e.preventDefault(); mutation.mutate(new FormData(e.currentTarget)); }}>
        <NewUsernameField />
        <Field label="Email (optional)" name="email" type="email" maxLength={254} autoComplete="email" />
        <NewPasswordField />
        <ErrorMessage error={mutation.error} />
        <button disabled={mutation.isPending}>Register</button>
      </form>
      <p>Already have an account? <Link to="/login">Log in</Link></p>
    </AuthPage>
  );
}
