import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useSedi } from "@/hooks/use-sedi";

afterEach(() => vi.unstubAllGlobals());

describe("Sedi del catalogo cliente", () => {
  it("usa nomi e ID restituiti dal database anche quando cambiano", async () => {
    const fetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify([
          { id: 37, nome: "Torino Lingotto", citta: "Torino" },
          { id: 91, nome: "Stresa", citta: "Stresa" },
        ]),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetch);
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
    const { result, unmount } = renderHook(() => useSedi("token-test"), {
      wrapper,
    });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.sedi.map((sede) => sede.id)).toEqual([37, 91]);
    expect(result.current.nomeSede(37)).toBe("Torino Lingotto");
    expect(result.current.nomeSede(91)).toBe("Stresa");
    expect(result.current.nomeSede(8)).toBe("Sede 8");
    expect(fetch.mock.calls[0]?.[0]).toContain("/veicoli/sedi");
    unmount();
    queryClient.clear();
  });
});
