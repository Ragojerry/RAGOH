/** Supervisor: pick points (free or held by a team-mate) and give them to this collector. */
import { router, useFocusEffect, useLocalSearchParams, useNavigation } from "expo-router";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Alert, FlatList, Pressable, Text, View } from "react-native";
import { Button, Chip, ErrorText, Input, Muted, colors, styles } from "@/components/ui";
import { assignPoints, roster, teamPoints, type PointRow, type TeamMember } from "@/lib/team";

type Filter = "free" | "others" | "all";

export default function AssignPoints() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const navigation = useNavigation();
  const [rows, setRows] = useState<PointRow[] | null>(null);
  const [mates, setMates] = useState<TeamMember[]>([]);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [filter, setFilter] = useState<Filter>("free");
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setMates(await roster());
    try {
      setRows(await teamPoints());
      setError(null);
    } catch {
      setError("Giving points needs a connection.");
    }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const who = mates.find((m) => m.id === id)?.full_name ?? "Collector";
  useEffect(() => navigation.setOptions({ title: `Give points to ${who.split(" ")[0]}` }), [navigation, who]);
  const nameOf = (uid: string | null) => (uid ? mates.find((m) => m.id === uid)?.full_name ?? "another team" : "");

  const shown = useMemo(() => {
    const open = (r: PointRow) => !r.status || ["pending", "en_route", "arrived"].includes(r.status);
    return (rows ?? [])
      .filter((r) => r.holder !== id && open(r))
      .filter((r) => (filter === "free" ? !r.holder : filter === "others" ? !!r.holder : true))
      .filter((r) => !q || `${r.name} ${r.external_id}`.toLowerCase().includes(q.toLowerCase()));
  }, [rows, filter, q, id]);

  const toggle = (pid: string) =>
    setPicked((cur) => {
      const next = new Set(cur);
      if (next.has(pid)) next.delete(pid);
      else next.add(pid);
      return next;
    });

  const submit = async () => {
    const fromOthers = (rows ?? []).filter((r) => picked.has(r.id) && r.holder).length;
    const go = async () => {
      setBusy(true);
      try {
        const r = await assignPoints(id, [...picked], fromOthers > 0);
        Alert.alert(
          "Points given",
          `${r.created + r.moved} point(s) now with ${who.split(" ")[0]}${r.moved ? ` (${r.moved} moved from team-mates)` : ""}.` +
            (r.skipped.length ? ` ${r.skipped.length} could not be given (already started or done).` : "") +
            " They get them at their next sync.",
        );
        router.back();
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setBusy(false);
      }
    };
    if (fromOthers) {
      Alert.alert("Move points?", `${fromOthers} of these are with other collectors. They will lose them.`, [
        { text: "Cancel", style: "cancel" },
        { text: "Move them", onPress: go },
      ]);
    } else go();
  };

  return (
    <View style={styles.screen}>
      <View style={{ padding: 12, gap: 8 }}>
        <View style={styles.row}>
          {(["free", "others", "all"] as Filter[]).map((f) => (
            <Button key={f} title={f === "free" ? "Free" : f === "others" ? "With others" : "All"} variant={filter === f ? "primary" : "secondary"} onPress={() => setFilter(f)} style={{ flex: 1, minHeight: 44 }} />
          ))}
        </View>
        <Input value={q} onChangeText={setQ} placeholder="Search name or ID" />
        <ErrorText>{error}</ErrorText>
        {rows && <Muted>{shown.length} point(s) · {picked.size} picked</Muted>}
      </View>
      <FlatList
        data={shown}
        keyExtractor={(r) => r.id}
        contentContainerStyle={{ paddingHorizontal: 12, gap: 6, paddingBottom: 100 }}
        ListEmptyComponent={rows ? <Muted>No points here.</Muted> : <Muted>Loading…</Muted>}
        renderItem={({ item: r }) => {
          const on = picked.has(r.id);
          return (
            <Pressable onPress={() => toggle(r.id)} style={[styles.card, { flexDirection: "row", alignItems: "center", gap: 10, borderColor: on ? colors.primary : colors.border, backgroundColor: on ? "#E7F3EC" : "#fff" }]}>
              <View style={{ width: 22, height: 22, borderRadius: 4, borderWidth: 2, borderColor: colors.primary, backgroundColor: on ? colors.primary : "#fff" }} />
              <View style={{ flex: 1 }}>
                <Text style={{ fontSize: 16, fontWeight: "700", color: colors.text }}>{r.name}</Text>
                <Muted>{r.external_id}</Muted>
              </View>
              {r.holder ? <Chip text={nameOf(r.holder)} tone="warn" /> : <Chip text="Free" tone="ok" />}
            </Pressable>
          );
        }}
      />
      <View style={{ position: "absolute", left: 12, right: 12, bottom: 12, gap: 8 }}>
        <View style={styles.row}>
          <Button title="Pick all shown" variant="secondary" onPress={() => setPicked(new Set([...picked, ...shown.map((r) => r.id)]))} style={{ flex: 1 }} />
          <Button title={`Give ${picked.size}`} onPress={submit} loading={busy} disabled={!picked.size} style={{ flex: 1 }} />
        </View>
      </View>
    </View>
  );
}
