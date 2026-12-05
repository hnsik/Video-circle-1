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
  const [appRelease, setAppRelease] = useState("");
  const [appMessage, setAppMessage] = useState("");
  const [appBusy, setAppBusy] = useState(false);

  async function checkApp() {
    const bridge = window.pywebview?.api;
    if (!bridge?.check_app_update) {
      setAppMessage("Автообновление доступно из Windows-приложения.");
      return;
    }
    setAppBusy(true);
    setAppRelease("");
    setAppMessage("Проверяем GitHub Releases…");
    try {
      const update = await bridge.check_app_update();
      setAppRelease(update.available);
      setAppMessage(update.available ? `Доступна версия ${update.available}`
        : update.supported ? "Более новой версии нет." : "Автообновление доступно в собранной Windows-версии.");
    } catch (reason) {
      setAppMessage(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setAppBusy(false);
    }
  }

  async function installApp() {
    const bridge = window.pywebview?.api;
    if (!bridge?.install_app_update) return;
    setAppBusy(true);
    setAppMessage("Скачиваем и проверяем обновление. После установки приложение перезапустится.");
    try {
      await bridge.install_app_update(appRelease);
    } catch (reason) {
      setAppMessage(reason instanceof Error ? reason.message : String(reason));
      setAppBusy(false);
    }
  }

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
      <div className="flex flex-wrap gap-2">
        <button type="button" className={BUTTON} disabled={appBusy} onClick={checkApp}>
          Проверить версию приложения
        </button>
        {appRelease && (
          <button type="button" className={BUTTON} disabled={appBusy} onClick={installApp}>
            Скачать и установить {appRelease}
          </button>
        )}
      </div>
      {appRelease && <p className="text-xs text-slate-400">Перед установкой завершите обработку видео и закройте отдельное окно редактора кружочков.</p>}
      {appMessage && <p role="status" className="text-xs text-slate-300">{appMessage}</p>}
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
