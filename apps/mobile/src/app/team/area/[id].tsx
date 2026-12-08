/** Supervisor: draw a collector's work area by tapping its corners on the map. */
import { Camera, GeoJSONSource, Layer, Map } from "@maplibre/maplibre-react-native";
import { router, useFocusEffect, useLocalSearchParams, useNavigation } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Alert, Pressable, Text, View } from "react-native";
import { AreaLayers, useMapStyle } from "@/components/PointsMap";
import { Button, ErrorText, Input, Muted, colors, styles } from "@/components/ui";
import { areaCenter, areasFor } from "@/lib/areaGeo";
import { currentLocation } from "@/lib/location";
import { roster, saveWorkArea, teamPoints, type PointRow } from "@/lib/team";
import type { WorkArea } from "@/lib/types";
import { allWorkAreas } from "@/lib/workArea";

function Toggle({ on, onPress, label }: { on: boolean; onPress: () => void; label: string }) {
  return (
    <Pressable onPress={onPress} style={[styles.row, { paddingVertical: 4 }]} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
      <View style={{ width: 22, height: 22, borderRadius: 4, borderWidth: 2, borderColor: colors.primary, backgroundColor: on ? colors.primary : "#fff" }} />
      <Text style={{ fontSize: 15, color: colors.text, flex: 1 }}>{label}</Text>
    </Pressable>
  );
}

export default function DrawArea() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const navigation = useNavigation();
  const style = useMapStyle();
  const [name, setName] = useState("");
  const [who, setWho] = useState("Collector");
  const [corners, setCorners] = useState<[number, number][]>([]);
  const [existing, setExisting] = useState<WorkArea[]>([]);
  const [points, setPoints] = useState<PointRow[]>([]);
  const [center, setCenter] = useState<[number, number] | null>(null);
  const [replace, setReplace] = useState(true);
  const [assign, setAssign] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const m = (await roster()).find((r) => r.id === id);
    if (m) setWho(m.full_name);
    const today = new Date().toISOString().slice(0, 10);
    const mine = areasFor(await allWorkAreas(), id, today);
    setExisting(mine);
    const c = mine[0] ? areaCenter(mine[0]) : null;
    if (c) setCenter(c);
    else {
      const me = await currentLocation(8000);
      setCenter(me ? [me.lon, me.lat] : [7.49, 9.06]);
    }
    teamPoints().then(setPoints).catch(() => setPoints([]));
  }, [id]);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => navigation.setOptions({ title: `Work area: ${who}` }), [navigation, who]);

  const shape = corners.length >= 3
    ? { type: "Feature" as const, properties: {}, geometry: { type: "Polygon" as const, coordinates: [[...corners, corners[0]!]] } }
    : corners.length === 2
      ? { type: "Feature" as const, properties: {}, geometry: { type: "LineString" as const, coordinates: corners } }
      : null;

  const save = async () => {
    if (corners.length < 3) return;
    setBusy(true);
    setError(null);
    try {
      const r = await saveWorkArea(id, name.trim() || `${who.split(" ")[0]}'s area`, corners, replace, assign);
      const a = r.assigned;
      Alert.alert(
        "Work area saved",
        `${r.area.points_inside} point(s) inside.` +
          (a ? ` ${a.created + a.moved} given to ${who.split(" ")[0]}${a.skipped.length ? `, ${a.skipped.length} left (already started, done or with someone else)` : ""}.` : "") +
          " Their phone gets it at the next sync.",
      );
      router.back();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Saving needs a connection.");
    } finally {
      setBusy(false);
    }
  };

  if (!style || !center) return <View style={{ flex: 1, backgroundColor: "#EEF2EF" }} />;
  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <View style={{ flex: 1 }}>
        <Map
          style={{ flex: 1 }} mapStyle={style} attribution compass={false} logo={false}
          onPress={(e) => {
            const [lon, lat] = e.nativeEvent.lngLat as [number, number];
            setCorners((c) => [...c, [lon, lat]]);
          }}
        >
          <Camera initialViewState={{ center, zoom: 14 }} />
          <AreaLayers areas={existing} id="old" color="#98A2B3" />
          {points.length > 0 && (
            <GeoJSONSource
              id="pts"
              data={{
                type: "FeatureCollection",
                features: points.map((p) => ({
                  type: "Feature", properties: { mine: p.holder === id ? 1 : 0 }, geometry: { type: "Point", coordinates: [p.lon, p.lat] },
                })),
              }}
            >
              <Layer id="pts-c" type="circle" paint={{ "circle-radius": 4, "circle-color": ["case", ["==", ["get", "mine"], 1], "#0F5132", "#98A2B3"], "circle-stroke-color": "#fff", "circle-stroke-width": 1 }} />
            </GeoJSONSource>
          )}
          {shape && (
            <GeoJSONSource id="draft" data={shape}>
              {corners.length >= 3 ? <Layer id="draft-fill" type="fill" paint={{ "fill-color": "#6941C6", "fill-opacity": 0.15 }} /> : null}
              <Layer id="draft-line" type="line" paint={{ "line-color": "#6941C6", "line-width": 3 }} />
            </GeoJSONSource>
          )}
          {corners.length > 0 && (
            <GeoJSONSource
              id="corners"
              data={{ type: "FeatureCollection", features: corners.map((c) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: c } })) }}
            >
              <Layer id="corners-c" type="circle" paint={{ "circle-radius": 6, "circle-color": "#6941C6", "circle-stroke-color": "#fff", "circle-stroke-width": 2 }} />
            </GeoJSONSource>
          )}
        </Map>
        <View style={{ position: "absolute", top: 8, left: 8, right: 8, backgroundColor: "rgba(255,255,255,0.94)", borderRadius: 10, padding: 10 }}>
          <Text style={{ fontSize: 15, color: colors.text }}>
            {corners.length < 3 ? `Tap the map to mark the corners of the area (${corners.length} so far, at least 3).` : `${corners.length} corners. Keep tapping to add more, or save below.`}
          </Text>
          {existing.length > 0 && <Muted>Grey dashed line: current area ({existing.map((a) => a.name).join(", ")}).</Muted>}
        </View>
      </View>
      <View style={{ padding: 12, gap: 8, backgroundColor: "#fff", borderTopWidth: 1, borderColor: colors.border }}>
        <View style={styles.row}>
          <Button title="Undo" variant="secondary" disabled={!corners.length} onPress={() => setCorners((c) => c.slice(0, -1))} style={{ flex: 1 }} />
          <Button title="Clear" variant="secondary" disabled={!corners.length} onPress={() => setCorners([])} style={{ flex: 1 }} />
        </View>
        <Input value={name} onChangeText={setName} placeholder="Area name (e.g. Ward 3 north)" />
        {existing.length > 0 && <Toggle on={replace} onPress={() => setReplace(!replace)} label="Replace the current area" />}
        <Toggle on={assign} onPress={() => setAssign(!assign)} label={`Give ${who.split(" ")[0]} all free points inside`} />
        <ErrorText>{error}</ErrorText>
        <Button title="Save work area" onPress={save} loading={busy} disabled={corners.length < 3} />
      </View>
    </View>
  );
}
