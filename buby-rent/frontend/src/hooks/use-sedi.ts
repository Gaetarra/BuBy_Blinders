import { useQuery } from "@tanstack/react-query";
import { getSediNoleggio } from "@/lib/api";

/** Le sedi e i loro ID arrivano dallo stesso database della ricerca veicoli. */
export function useSedi(token: string | undefined) {
  const query = useQuery({
    queryKey: ["sedi-noleggio", token],
    queryFn: () => getSediNoleggio(token!),
    enabled: Boolean(token),
    staleTime: 5 * 60 * 1000,
  });
  const sedi = query.data ?? [];
  const nomeSede = (id: number | null | undefined) =>
    sedi.find((sede) => sede.id === id)?.nome ??
    (id == null ? "Sede non disponibile" : `Sede ${id}`);
  return { ...query, sedi, nomeSede };
}
