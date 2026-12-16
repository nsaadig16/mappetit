import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Page, type Role, type User } from "../api.ts";
import { ErrorMessage, Field, NewPasswordField, NewUsernameField } from "../components.tsx";

// Admin page: list (with role filter and pages), create, edit, change role and delete users.
export default function Users() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [role, setRole] = useState<Role | "">("");
  const [editing, setEditing] = useState<User | null>(null);
  const users = useQuery({
    queryKey: ["users", page, role],
    queryFn: async () =>
      (await api.get<Page<User>>("/users", { params: { page, limit: 10, role: role || undefined } })).data,
    placeholderData: keepPreviousData,
  });

  const refresh = () => queryClient.invalidateQueries();
  const create = useMutation({
    mutationFn: ({ form }: { form: HTMLFormElement }) => {
      const data = new FormData(form);
      return api.post("/auth/register", {
        username: data.get("username"),
        email: data.get("email") || null,
        password: data.get("password"),
        role: data.get("role"),
      });
    },
    onSuccess: (_response, { form }) => { form.reset(); return refresh(); },
  });
  // The password is only sent if the admin wrote a new one.
  const edit = useMutation({
    mutationFn: ({ id, data }: { id: string; data: FormData }) =>
      api.put(`/users/${id}`, {
        email: data.get("email") || null,
        ...(data.get("password") ? { password: data.get("password") } : {}),
      }),
    onSuccess: () => { setEditing(null); return refresh(); },
  });
  const changeRole = useMutation({
    mutationFn: ({ id, role }: { id: string; role: Role }) => api.put(`/users/${id}/role`, { role }),
    onSuccess: refresh,
  });
  const remove = useMutation({ mutationFn: (id: string) => api.delete(`/users/${id}`), onSuccess: refresh });

  const pages = Math.max(users.data?.meta.pages ?? 1, 1);
  return (
    <>
      <h1>Users</h1>
      <section>
        <h2>Create user</h2>
        <form className="row" onSubmit={(e) => { e.preventDefault(); create.mutate({ form: e.currentTarget }); }}>
          <NewUsernameField />
          <Field label="Email (optional)" name="email" type="email" maxLength={254} />
          <NewPasswordField />
          <label>
            Role
            <select name="role"><option>user</option><option>admin</option></select>
          </label>
          <button disabled={create.isPending}>Create</button>
        </form>
        <ErrorMessage error={create.error} />
        {create.isSuccess && <p className="success" role="status">User created.</p>}
      </section>

      {editing && (
        <section>
          <h2>Edit {editing.username}</h2>
          <form key={editing.id} className="row" onSubmit={(e) => { e.preventDefault(); edit.mutate({ id: editing.id, data: new FormData(e.currentTarget) }); }}>
            <Field label="Email" name="email" type="email" maxLength={254} defaultValue={editing.email ?? ""} autoFocus />
            <NewPasswordField label="New password (empty: no change)" required={false} />
            <button disabled={edit.isPending}>Save</button>
            <button type="button" className="secondary" onClick={() => setEditing(null)}>Cancel</button>
          </form>
          <ErrorMessage error={edit.error} />
        </section>
      )}

      <section>
        <label className="filter">
          Filter by role
          <select value={role} onChange={(e) => { setRole(e.target.value as Role | ""); setPage(1); }}>
            <option value="">all</option><option>user</option><option>admin</option>
          </select>
        </label>
        <ErrorMessage error={users.error ?? changeRole.error ?? remove.error} />
        <div className="table">
          <table>
            <thead><tr><th>Username</th><th>Email</th><th>Role</th><th>Created</th><th>Actions</th></tr></thead>
            <tbody>
              {users.data?.data.map((user) => (
                <tr key={user.id}>
                  <td>{user.username}</td>
                  <td>{user.email ?? "—"}</td>
                  <td>
                    <select aria-label={`Role of ${user.username}`} value={user.role} disabled={changeRole.isPending} onChange={(e) => changeRole.mutate({ id: user.id, role: e.target.value as Role })}>
                      <option>user</option><option>admin</option>
                    </select>
                  </td>
                  <td>{new Date(user.created_at).toLocaleDateString()}</td>
                  <td className="actions">
                    <button className="secondary" aria-label={`Edit ${user.username}`} onClick={() => { edit.reset(); setEditing(user); }}>Edit</button>
                    <button className="danger" aria-label={`Delete ${user.username}`} disabled={remove.isPending} onClick={() => confirm(`Delete ${user.username}?`) && remove.mutate(user.id)}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="pager">
          <button className="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span>Page {page} of {pages} · {users.data?.meta.total ?? 0} users</span>
          <button className="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      </section>
    </>
  );
}
