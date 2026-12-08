import { useEffect, useState } from 'react';

export function useRequest(url, run = 0) {
  const [state, setState] = useState(null);
  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`Request failed (${response.status}).`);
        return response.json();
      })
      .then((data) => {
        if (!controller.signal.aborted) setState({ url, run, data });
      })
      .catch((error) => {
        if (!controller.signal.aborted) setState({ url, run, error: error.message });
      });
    return () => controller.abort();
  }, [url, run]);

  return state?.url === url && state.run === run ? state : { pending: Boolean(url) };
}
