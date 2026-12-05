import { useEffect, useState } from "react";
import { api, type ComponentStatus } from "../api";

const BUTTON =
  "rounded-lg border border-[#343B50] px-3 py-1.5 text-xs text-slate-200 hover:bg-[#252C40] disabled:opacity-50";

export function ComponentUpdates({
  appVersion,
  onChanged,
}: {
  appVersion?: string;
  onChanged: () => Promise<void>;
}) {
  const [status, setStatus] = useState<ComponentStatus | null>(null);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.components().then((result) => {
      if (active) setStatus(result);
    }).catch((reason: Error) => {
      if (active) setError(reason.message);
    });
    return () => { active = false; };
  }, []);

  async function check() {
    setBusy("Проверяем релизы…");
    setMessage("");
    setError("");
    try {
      setStatus(await api.components(true));
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy("");
    }
  }

  async function change(name: string, action: "install" | "rollback", version: string) {
    setBusy(action === "install" ? `Скачиваем ${name}…` : `Восстанавливаем ${name}…`);
    setMessage("");
    setError("");
    try {
      setStatus(await api.changeComponent(name, action, version));
      setMessage(`Версия ${name} изменена. Перезапустите приложение и бот перед новыми задачами.`);
      await onChanged();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy("");
    }
  }

  return (
    <>
    <section className="rounded-xl border border-[#232838] bg-[#151821] p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white">Обновление приложения</h2>
        <a href="https://github.com/hnsik/Video-circle-1/releases"
          target="_blank" rel="noopener noreferrer" className={BUTTON}>
          Скачать обновление на GitHub
        </a>
      </div>
      {appVersion && <p className="text-xs text-slate-400">Установлена версия {appVersion}</p>}
      <p className="text-xs text-slate-400">
        На GitHub войдите в аккаунт, скачайте ZIP обновления, распакуйте его в новую папку
        и запустите boCut.exe. Закройте старую версию перед запуском новой.
      </p>
    </section>
    <section className="rounded-xl border border-[#232838] bg-[#151821] p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-white">Обновления компонентов</h2>
        <button type="button" className={BUTTON} disabled={!!busy || status?.supported === false} onClick={check}>
          Проверить обновления
        </button>
      </div>
      {status?.supported === false && (
        <p className="text-xs text-slate-400">Обновление и откат компонентов доступны в Windows x64.</p>
      )}
      <ul className="divide-y divide-[#232838]">
        {status?.components.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <div className="space-y-1 text-xs">
              <p className="font-medium text-slate-100">{item.id}</p>
              <p className="text-slate-400">
                Текущая версия {item.current || "не определена"}
                {item.available && ` · Последний релиз ${item.available}`}
              </p>
              {item.error && <p className="text-amber-300">{item.error}</p>}
            </div>
            <div className="flex flex-wrap gap-2">
              {item.can_install && (
                <button type="button" className={BUTTON} disabled={!!busy}
                  onClick={() => change(item.id, "install", item.available)}>Установить {item.available}</button>
              )}
              {item.can_rollback && (
                <button type="button" className={BUTTON} disabled={!!busy}
                  onClick={() => change(item.id, "rollback", item.rollback_target)}>Откатить ({item.rollback_target})</button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {(busy || message) && <p role="status" className="text-xs text-slate-300">{busy || message}</p>}
      {error && <p role="alert" className="text-xs text-rose-300">{error}</p>}
    </section>
    </>
  );
}
