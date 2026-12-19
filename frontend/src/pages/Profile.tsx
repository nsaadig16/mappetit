import { useMutation, useQueryClient } from "@tanstack/react-query";
import { flushSync } from "react-dom";
import { useNavigate } from "react-router-dom";
import { api, setSession } from "../api.ts";
import { useMe } from "../auth.ts";
import { ErrorMessage, Field, NewPasswordField, PageHeader } from "../components.tsx";

// Own account: change the email, change the password and delete the account.
// Changing the password revokes the refresh tokens, so the user has to log in again.
export default function Profile() {
  const me = useMe().data!;
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  // flushSync: PrivateLayout must redirect first, or its redirect would erase the notice.
  const leave = (notice: string) => {
    flushSync(() => setSession(null));
    navigate("/login", { replace: true, state: { notice } });
  };
  const email = useMutation({
    mutationFn: (form: FormData) => api.put(`/users/${me.id}`, { email: form.get("email") || null }),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const password = useMutation({
    mutationFn: (form: FormData) => api.put(`/users/${me.id}`, { password: form.get("password") }),
    onSuccess: () => leave("Password changed. Log in with the new one."),
  });
  const remove = useMutation({
    mutationFn: () => api.delete(`/users/${me.id}`),
    onSuccess: () => leave("Your account has been deleted."),
  });

  return (
    <>
      <PageHeader title="Profile" />
      <section className="card settings">
        <div>
          <h2>{me.username}</h2>
          <p className="muted">{me.role === "admin" ? "Administrator" : "User"} since {new Date(me.created_at).toLocaleDateString()}</p>
        </div>
        <form onSubmit={(e) => { e.preventDefault(); email.mutate(new FormData(e.currentTarget)); }}>
          <Field label="Email" name="email" type="email" maxLength={254} defaultValue={me.email ?? ""} />
          <ErrorMessage error={email.error} />
          {email.isSuccess && <p className="success" role="status">Email saved.</p>}
          <button disabled={email.isPending}>Save email</button>
        </form>
      </section>
      <section className="card settings">
        <div>
          <h2>Change password</h2>
          <p className="muted">You will have to log in again on all your devices.</p>
        </div>
        <form onSubmit={(e) => { e.preventDefault(); password.mutate(new FormData(e.currentTarget)); }}>
          <NewPasswordField label="New password (min. 8 characters)" />
          <ErrorMessage error={password.error} />
          <button disabled={password.isPending}>Change password</button>
        </form>
      </section>
      <section className="card settings">
        <div>
          <h2>Delete account</h2>
          <p className="muted">You will lose access and the username cannot be used again.</p>
        </div>
        <div>
          <ErrorMessage error={remove.error} />
          <button className="danger" disabled={remove.isPending} onClick={() => confirm("Delete your account?") && remove.mutate()}>
            Delete my account
          </button>
        </div>
      </section>
    </>
  );
}
