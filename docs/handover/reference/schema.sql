--
-- PostgreSQL database dump
--

\restrict uhZxfG6RBJH3AlXnsXx9tYYI9cVOIVOO0PcsO2sNtoHGMmmojiXw3XLRpyHE3gk


SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: postgis; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA public;


--
-- Name: EXTENSION postgis; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION postgis IS 'PostGIS geometry and geography spatial types and functions';


--
-- Name: area_level; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.area_level AS ENUM (
    'country',
    'state',
    'lga',
    'ward',
    'settlement'
);


--
-- Name: assignment_kind; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.assignment_kind AS ENUM (
    'visit',
    'backcheck'
);


--
-- Name: assignment_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.assignment_status AS ENUM (
    'pending',
    'en_route',
    'arrived',
    'in_progress',
    'completed',
    'not_found',
    'refused',
    'skipped'
);


--
-- Name: backcheck_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.backcheck_status AS ENUM (
    'assigned',
    'completed',
    'cancelled'
);


--
-- Name: flag_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.flag_status AS ENUM (
    'new',
    'acknowledged',
    'under_review',
    'resolved',
    'dismissed'
);


--
-- Name: form_kind; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.form_kind AS ENUM (
    'survey',
    'supervision',
    'backcheck'
);


--
-- Name: point_type; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.point_type AS ENUM (
    'household',
    'settlement',
    'facility',
    'school',
    'other'
);


--
-- Name: severity; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.severity AS ENUM (
    'low',
    'medium',
    'high'
);


--
-- Name: team_role; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.team_role AS ENUM (
    'collector',
    'supervisor'
);


--
-- Name: user_role; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.user_role AS ENUM (
    'collector',
    'supervisor',
    'manager',
    'admin'
);


--
-- Name: user_status; Type: TYPE; Schema: public; Owner: -
--

CREATE TYPE public.user_status AS ENUM (
    'active',
    'disabled'
);


--
-- Name: ragoh_ensure_gps_partition(date); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.ragoh_ensure_gps_partition(month_start date) RETURNS void
    LANGUAGE plpgsql
    AS $$
DECLARE
  start_d date := date_trunc('month', month_start)::date;
  end_d date := (date_trunc('month', month_start) + interval '1 month')::date;
  part text := format('gps_points_%s', to_char(start_d, 'YYYY_MM'));
BEGIN
  IF to_regclass(part) IS NULL THEN
    EXECUTE format(
      'CREATE TABLE %I PARTITION OF gps_points FOR VALUES FROM (%L) TO (%L)',
      part, start_d, end_d
    );
  END IF;
END;
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: admin_areas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_areas (
    id uuid NOT NULL,
    parent_id uuid,
    level public.area_level NOT NULL,
    name character varying(200) NOT NULL,
    code character varying(64) NOT NULL,
    path text NOT NULL,
    geom public.geometry(MultiPolygon,4326),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: api_tokens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.api_tokens (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    name character varying(100) NOT NULL,
    prefix character varying(12) NOT NULL,
    token_hash character varying(128) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    expires_at timestamp with time zone,
    last_used_at timestamp with time zone,
    revoked_at timestamp with time zone
);


--
-- Name: app_config; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.app_config (
    key character varying(100) NOT NULL,
    value jsonb NOT NULL
);


--
-- Name: assignments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.assignments (
    id uuid NOT NULL,
    visit_point_id uuid NOT NULL,
    collector_id uuid NOT NULL,
    planned_date date,
    status public.assignment_status NOT NULL,
    status_reason text,
    status_changed_at timestamp with time zone,
    assigned_by uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    kind public.assignment_kind DEFAULT 'visit'::public.assignment_kind NOT NULL,
    note text
);


--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.audit_logs (
    id uuid NOT NULL,
    actor_id uuid,
    action character varying(80) NOT NULL,
    entity character varying(80),
    entity_id character varying(80),
    details jsonb NOT NULL,
    ip character varying(64),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: backchecks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.backchecks (
    id uuid NOT NULL,
    visit_point_id uuid NOT NULL,
    original_submission_id uuid,
    original_collector_id uuid NOT NULL,
    assigned_to uuid NOT NULL,
    requested_by uuid NOT NULL,
    flag_id uuid,
    assignment_id uuid NOT NULL,
    status public.backcheck_status NOT NULL,
    backcheck_submission_id uuid,
    match jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    completed_at timestamp with time zone
);


--
-- Name: campaigns; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.campaigns (
    id uuid NOT NULL,
    organisation_id uuid NOT NULL,
    name character varying(200) NOT NULL,
    type character varying(50) NOT NULL,
    start_date date,
    end_date date,
    work_start_time time without time zone,
    work_end_time time without time zone,
    timezone character varying(64) NOT NULL,
    config jsonb NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: collector_day_summaries; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.collector_day_summaries (
    user_id uuid NOT NULL,
    local_date date NOT NULL,
    distance_m double precision NOT NULL,
    n_gps_points integer NOT NULL,
    n_mock_points integer NOT NULL,
    n_stops integer NOT NULL,
    n_stops_at_points integer NOT NULL,
    total_dwell_s integer NOT NULL,
    median_dwell_s integer NOT NULL,
    moving_s integer NOT NULL,
    stationary_s integer NOT NULL,
    n_gaps integer NOT NULL,
    gap_s integer NOT NULL,
    first_activity timestamp with time zone,
    last_activity timestamp with time zone,
    assigned integer NOT NULL,
    completed integer NOT NULL,
    n_submissions integer NOT NULL,
    computed_at timestamp with time zone DEFAULT now() NOT NULL,
    risk_score integer DEFAULT 0 NOT NULL,
    risk_breakdown jsonb DEFAULT '{}'::jsonb NOT NULL
);


--
-- Name: consents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.consents (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    notice_version character varying(20) NOT NULL,
    accepted_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: device_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.device_events (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    type character varying(40) NOT NULL,
    occurred_at timestamp with time zone NOT NULL,
    details jsonb NOT NULL,
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: devices; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.devices (
    id uuid NOT NULL,
    user_id uuid,
    model character varying(120),
    android_version character varying(20),
    app_version character varying(20),
    push_token text,
    is_blocked boolean NOT NULL,
    last_seen_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    blocked_at timestamp with time zone,
    blocked_by uuid,
    block_reason character varying(300),
    wipe_requested boolean DEFAULT false NOT NULL,
    wiped_at timestamp with time zone
);


--
-- Name: flag_actions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.flag_actions (
    id uuid NOT NULL,
    flag_id uuid NOT NULL,
    actor_id uuid,
    action character varying(30) NOT NULL,
    comment text,
    data jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: flags; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.flags (
    id uuid NOT NULL,
    rule_id character varying(10) NOT NULL,
    campaign_id uuid,
    collector_id uuid NOT NULL,
    local_date date NOT NULL,
    subject_type character varying(30) NOT NULL,
    subject_id character varying(80) NOT NULL,
    severity public.severity NOT NULL,
    title character varying(200) NOT NULL,
    details jsonb NOT NULL,
    status public.flag_status NOT NULL,
    escalated boolean NOT NULL,
    collector_visible boolean NOT NULL,
    resolution_comment text,
    resolved_by uuid,
    resolved_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: form_versions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.form_versions (
    id uuid NOT NULL,
    form_id uuid NOT NULL,
    version character varying(50) NOT NULL,
    schema jsonb NOT NULL,
    xlsform bytea NOT NULL,
    published_by uuid,
    published_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: forms; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.forms (
    id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    id_string character varying(100) NOT NULL,
    name character varying(200) NOT NULL,
    kind public.form_kind NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: gps_points; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gps_points (
    id uuid NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    accuracy_m double precision,
    altitude_m double precision,
    speed_mps double precision,
    bearing double precision,
    battery_pct integer,
    is_mock boolean NOT NULL,
    provider character varying(20),
    network_type character varying(20),
    received_at timestamp with time zone DEFAULT now() NOT NULL
)
PARTITION BY RANGE (recorded_at);


--
-- Name: gps_points_2026_11; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gps_points_2026_11 (
    id uuid NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    accuracy_m double precision,
    altitude_m double precision,
    speed_mps double precision,
    bearing double precision,
    battery_pct integer,
    is_mock boolean NOT NULL,
    provider character varying(20),
    network_type character varying(20),
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: gps_points_2026_12; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gps_points_2026_12 (
    id uuid NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    accuracy_m double precision,
    altitude_m double precision,
    speed_mps double precision,
    bearing double precision,
    battery_pct integer,
    is_mock boolean NOT NULL,
    provider character varying(20),
    network_type character varying(20),
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: gps_points_2027_01; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gps_points_2027_01 (
    id uuid NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    accuracy_m double precision,
    altitude_m double precision,
    speed_mps double precision,
    bearing double precision,
    battery_pct integer,
    is_mock boolean NOT NULL,
    provider character varying(20),
    network_type character varying(20),
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: gps_points_2027_02; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gps_points_2027_02 (
    id uuid NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    accuracy_m double precision,
    altitude_m double precision,
    speed_mps double precision,
    bearing double precision,
    battery_pct integer,
    is_mock boolean NOT NULL,
    provider character varying(20),
    network_type character varying(20),
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: gps_points_2027_03; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gps_points_2027_03 (
    id uuid NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    accuracy_m double precision,
    altitude_m double precision,
    speed_mps double precision,
    bearing double precision,
    battery_pct integer,
    is_mock boolean NOT NULL,
    provider character varying(20),
    network_type character varying(20),
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: gps_points_default; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gps_points_default (
    id uuid NOT NULL,
    recorded_at timestamp with time zone NOT NULL,
    user_id uuid NOT NULL,
    shift_id uuid,
    device_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    accuracy_m double precision,
    altitude_m double precision,
    speed_mps double precision,
    bearing double precision,
    battery_pct integer,
    is_mock boolean NOT NULL,
    provider character varying(20),
    network_type character varying(20),
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: heartbeats; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.heartbeats (
    user_id uuid NOT NULL,
    device_id uuid,
    recorded_at timestamp with time zone NOT NULL,
    received_at timestamp with time zone DEFAULT now() NOT NULL,
    geom public.geometry(Point,4326),
    accuracy_m double precision,
    battery_pct integer,
    shift_active boolean NOT NULL,
    pending_count integer NOT NULL,
    app_version character varying(20)
);


--
-- Name: integration_states; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.integration_states (
    name character varying(40) NOT NULL,
    campaign_id uuid NOT NULL,
    cursor jsonb DEFAULT '{}'::jsonb NOT NULL,
    last_run_at timestamp with time zone,
    last_ok_at timestamp with time zone,
    last_status character varying(20),
    last_error text,
    last_stats jsonb DEFAULT '{}'::jsonb NOT NULL
);


--
-- Name: kpis; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.kpis (
    id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    form_id uuid NOT NULL,
    name character varying(200) NOT NULL,
    description text,
    agg character varying(20) NOT NULL,
    field character varying(200),
    filters jsonb DEFAULT '[]'::jsonb NOT NULL,
    numerator jsonb DEFAULT '[]'::jsonb NOT NULL,
    target double precision,
    higher_is_better boolean DEFAULT true NOT NULL,
    unit character varying(20),
    breakdown character varying(20) DEFAULT 'team'::character varying NOT NULL,
    "position" integer DEFAULT 0 NOT NULL,
    created_by uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.messages (
    id uuid NOT NULL,
    sender_id uuid NOT NULL,
    recipient_id uuid,
    team_id uuid,
    flag_id uuid,
    body text NOT NULL,
    sent_at timestamp with time zone DEFAULT now() NOT NULL,
    read_at timestamp with time zone
);


--
-- Name: notifications; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notifications (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    kind character varying(40) NOT NULL,
    title character varying(200) NOT NULL,
    body text NOT NULL,
    data jsonb NOT NULL,
    dedupe_key character varying(200),
    status character varying(20) NOT NULL,
    error text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: organisations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.organisations (
    id uuid NOT NULL,
    name character varying(200) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: refresh_tokens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.refresh_tokens (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    token_hash character varying(64) NOT NULL,
    device_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone,
    replaced_by_id uuid
);


--
-- Name: routes_planned; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.routes_planned (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    local_date date NOT NULL,
    mode character varying(20) NOT NULL,
    source character varying(20) NOT NULL,
    stop_order jsonb NOT NULL,
    geometry public.geometry(LineString,4326),
    distance_m double precision NOT NULL,
    duration_s integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: shifts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.shifts (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    device_id uuid,
    started_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone,
    end_reason character varying(30),
    start_geom public.geometry(Point,4326),
    end_geom public.geometry(Point,4326),
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: stops; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.stops (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    local_date date NOT NULL,
    shift_id uuid,
    started_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone NOT NULL,
    dwell_s integer NOT NULL,
    centroid public.geometry(Point,4326) NOT NULL,
    n_points integer NOT NULL,
    visit_point_id uuid,
    distance_to_point_m double precision,
    classification character varying(30) NOT NULL,
    submission_ids jsonb NOT NULL
);


--
-- Name: submission_media; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.submission_media (
    id uuid NOT NULL,
    submission_id uuid NOT NULL,
    field_name character varying(100) NOT NULL,
    filename character varying(200) NOT NULL,
    mime character varying(100) NOT NULL,
    size_bytes integer NOT NULL,
    storage_key text NOT NULL,
    uploaded_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: submissions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.submissions (
    id uuid NOT NULL,
    form_version_id uuid NOT NULL,
    user_id uuid NOT NULL,
    device_id uuid,
    shift_id uuid,
    assignment_id uuid,
    visit_point_id uuid,
    started_at timestamp with time zone NOT NULL,
    ended_at timestamp with time zone NOT NULL,
    duration_s integer NOT NULL,
    start_geom public.geometry(Point,4326),
    end_geom public.geometry(Point,4326),
    accuracy_m double precision,
    data jsonb NOT NULL,
    app_version character varying(20),
    clock_offset_s integer,
    received_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: team_members; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.team_members (
    id uuid NOT NULL,
    team_id uuid NOT NULL,
    user_id uuid NOT NULL,
    role_in_team public.team_role NOT NULL,
    active_from date DEFAULT CURRENT_DATE NOT NULL,
    active_to date
);


--
-- Name: teams; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.teams (
    id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    name character varying(200) NOT NULL,
    admin_area_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: user_area_access; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.user_area_access (
    user_id uuid NOT NULL,
    admin_area_id uuid NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id uuid NOT NULL,
    organisation_id uuid NOT NULL,
    username character varying(80) NOT NULL,
    full_name character varying(200) NOT NULL,
    phone character varying(32),
    email character varying(200),
    password_hash text NOT NULL,
    pin_hash text,
    role public.user_role NOT NULL,
    status public.user_status NOT NULL,
    language character varying(8) NOT NULL,
    last_login_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    relay_key bytea
);


--
-- Name: visit_points; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.visit_points (
    id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    external_id character varying(100) NOT NULL,
    name character varying(200) NOT NULL,
    type public.point_type NOT NULL,
    admin_area_id uuid,
    geom public.geometry(Point,4326) NOT NULL,
    geofence_m integer NOT NULL,
    priority integer NOT NULL,
    window_start time without time zone,
    window_end time without time zone,
    attributes jsonb NOT NULL,
    deleted_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: work_area_presence; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.work_area_presence (
    user_id uuid NOT NULL,
    inside boolean NOT NULL,
    since timestamp with time zone NOT NULL,
    alerted_at timestamp with time zone
);


--
-- Name: work_areas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.work_areas (
    id uuid NOT NULL,
    campaign_id uuid NOT NULL,
    collector_id uuid NOT NULL,
    name character varying(200) NOT NULL,
    geom public.geometry(MultiPolygon,4326) NOT NULL,
    valid_from date,
    valid_to date,
    is_active boolean DEFAULT true NOT NULL,
    source character varying(20) NOT NULL,
    created_by uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: gps_points_2026_11; Type: TABLE ATTACH; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points ATTACH PARTITION public.gps_points_2026_11 FOR VALUES FROM ('2026-11-01 00:00:00+00') TO ('2026-12-01 00:00:00+00');


--
-- Name: gps_points_2026_12; Type: TABLE ATTACH; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points ATTACH PARTITION public.gps_points_2026_12 FOR VALUES FROM ('2026-12-01 00:00:00+00') TO ('2027-01-01 00:00:00+00');


--
-- Name: gps_points_2027_01; Type: TABLE ATTACH; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points ATTACH PARTITION public.gps_points_2027_01 FOR VALUES FROM ('2027-01-01 00:00:00+00') TO ('2027-02-01 00:00:00+00');


--
-- Name: gps_points_2027_02; Type: TABLE ATTACH; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points ATTACH PARTITION public.gps_points_2027_02 FOR VALUES FROM ('2027-02-01 00:00:00+00') TO ('2027-03-01 00:00:00+00');


--
-- Name: gps_points_2027_03; Type: TABLE ATTACH; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points ATTACH PARTITION public.gps_points_2027_03 FOR VALUES FROM ('2027-03-01 00:00:00+00') TO ('2027-04-01 00:00:00+00');


--
-- Name: gps_points_default; Type: TABLE ATTACH; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points ATTACH PARTITION public.gps_points_default DEFAULT;


--
-- Name: admin_areas admin_areas_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_areas
    ADD CONSTRAINT admin_areas_code_key UNIQUE (code);


--
-- Name: admin_areas admin_areas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_areas
    ADD CONSTRAINT admin_areas_pkey PRIMARY KEY (id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: api_tokens api_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.api_tokens
    ADD CONSTRAINT api_tokens_pkey PRIMARY KEY (id);


--
-- Name: api_tokens api_tokens_token_hash_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.api_tokens
    ADD CONSTRAINT api_tokens_token_hash_key UNIQUE (token_hash);


--
-- Name: app_config app_config_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.app_config
    ADD CONSTRAINT app_config_pkey PRIMARY KEY (key);


--
-- Name: assignments assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assignments
    ADD CONSTRAINT assignments_pkey PRIMARY KEY (id);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- Name: backchecks backchecks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_pkey PRIMARY KEY (id);


--
-- Name: campaigns campaigns_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.campaigns
    ADD CONSTRAINT campaigns_pkey PRIMARY KEY (id);


--
-- Name: collector_day_summaries collector_day_summaries_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.collector_day_summaries
    ADD CONSTRAINT collector_day_summaries_pkey PRIMARY KEY (user_id, local_date);


--
-- Name: consents consents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consents
    ADD CONSTRAINT consents_pkey PRIMARY KEY (id);


--
-- Name: device_events device_events_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_events
    ADD CONSTRAINT device_events_pkey PRIMARY KEY (id);


--
-- Name: devices devices_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.devices
    ADD CONSTRAINT devices_pkey PRIMARY KEY (id);


--
-- Name: flag_actions flag_actions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flag_actions
    ADD CONSTRAINT flag_actions_pkey PRIMARY KEY (id);


--
-- Name: flags flags_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flags
    ADD CONSTRAINT flags_pkey PRIMARY KEY (id);


--
-- Name: flags flags_rule_id_collector_id_local_date_subject_type_subject__key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flags
    ADD CONSTRAINT flags_rule_id_collector_id_local_date_subject_type_subject__key UNIQUE (rule_id, collector_id, local_date, subject_type, subject_id);


--
-- Name: form_versions form_versions_form_id_version_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.form_versions
    ADD CONSTRAINT form_versions_form_id_version_key UNIQUE (form_id, version);


--
-- Name: form_versions form_versions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.form_versions
    ADD CONSTRAINT form_versions_pkey PRIMARY KEY (id);


--
-- Name: forms forms_campaign_id_id_string_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forms
    ADD CONSTRAINT forms_campaign_id_id_string_key UNIQUE (campaign_id, id_string);


--
-- Name: forms forms_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forms
    ADD CONSTRAINT forms_pkey PRIMARY KEY (id);


--
-- Name: gps_points gps_points_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points
    ADD CONSTRAINT gps_points_pkey PRIMARY KEY (id, recorded_at);


--
-- Name: gps_points_2026_11 gps_points_2026_11_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points_2026_11
    ADD CONSTRAINT gps_points_2026_11_pkey PRIMARY KEY (id, recorded_at);


--
-- Name: gps_points_2026_12 gps_points_2026_12_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points_2026_12
    ADD CONSTRAINT gps_points_2026_12_pkey PRIMARY KEY (id, recorded_at);


--
-- Name: gps_points_2027_01 gps_points_2027_01_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points_2027_01
    ADD CONSTRAINT gps_points_2027_01_pkey PRIMARY KEY (id, recorded_at);


--
-- Name: gps_points_2027_02 gps_points_2027_02_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points_2027_02
    ADD CONSTRAINT gps_points_2027_02_pkey PRIMARY KEY (id, recorded_at);


--
-- Name: gps_points_2027_03 gps_points_2027_03_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points_2027_03
    ADD CONSTRAINT gps_points_2027_03_pkey PRIMARY KEY (id, recorded_at);


--
-- Name: gps_points_default gps_points_default_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gps_points_default
    ADD CONSTRAINT gps_points_default_pkey PRIMARY KEY (id, recorded_at);


--
-- Name: heartbeats heartbeats_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.heartbeats
    ADD CONSTRAINT heartbeats_pkey PRIMARY KEY (user_id);


--
-- Name: integration_states integration_states_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integration_states
    ADD CONSTRAINT integration_states_pkey PRIMARY KEY (name, campaign_id);


--
-- Name: kpis kpis_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.kpis
    ADD CONSTRAINT kpis_pkey PRIMARY KEY (id);


--
-- Name: messages messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);


--
-- Name: notifications notifications_dedupe_key_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_dedupe_key_key UNIQUE (dedupe_key);


--
-- Name: notifications notifications_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);


--
-- Name: organisations organisations_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organisations
    ADD CONSTRAINT organisations_name_key UNIQUE (name);


--
-- Name: organisations organisations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.organisations
    ADD CONSTRAINT organisations_pkey PRIMARY KEY (id);


--
-- Name: refresh_tokens refresh_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_pkey PRIMARY KEY (id);


--
-- Name: refresh_tokens refresh_tokens_token_hash_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_token_hash_key UNIQUE (token_hash);


--
-- Name: routes_planned routes_planned_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.routes_planned
    ADD CONSTRAINT routes_planned_pkey PRIMARY KEY (id);


--
-- Name: shifts shifts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shifts
    ADD CONSTRAINT shifts_pkey PRIMARY KEY (id);


--
-- Name: stops stops_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.stops
    ADD CONSTRAINT stops_pkey PRIMARY KEY (id);


--
-- Name: submission_media submission_media_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submission_media
    ADD CONSTRAINT submission_media_pkey PRIMARY KEY (id);


--
-- Name: submission_media submission_media_submission_id_field_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submission_media
    ADD CONSTRAINT submission_media_submission_id_field_name_key UNIQUE (submission_id, field_name);


--
-- Name: submissions submissions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submissions
    ADD CONSTRAINT submissions_pkey PRIMARY KEY (id);


--
-- Name: team_members team_members_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_pkey PRIMARY KEY (id);


--
-- Name: teams teams_campaign_id_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_campaign_id_name_key UNIQUE (campaign_id, name);


--
-- Name: teams teams_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_pkey PRIMARY KEY (id);


--
-- Name: user_area_access user_area_access_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_area_access
    ADD CONSTRAINT user_area_access_pkey PRIMARY KEY (user_id, admin_area_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);


--
-- Name: visit_points visit_points_campaign_id_external_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.visit_points
    ADD CONSTRAINT visit_points_campaign_id_external_id_key UNIQUE (campaign_id, external_id);


--
-- Name: visit_points visit_points_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.visit_points
    ADD CONSTRAINT visit_points_pkey PRIMARY KEY (id);


--
-- Name: work_area_presence work_area_presence_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.work_area_presence
    ADD CONSTRAINT work_area_presence_pkey PRIMARY KEY (user_id);


--
-- Name: work_areas work_areas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.work_areas
    ADD CONSTRAINT work_areas_pkey PRIMARY KEY (id);


--
-- Name: ix_gps_points_user_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gps_points_user_time ON ONLY public.gps_points USING btree (user_id, recorded_at);


--
-- Name: gps_points_2026_11_user_id_recorded_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX gps_points_2026_11_user_id_recorded_at_idx ON public.gps_points_2026_11 USING btree (user_id, recorded_at);


--
-- Name: gps_points_2026_12_user_id_recorded_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX gps_points_2026_12_user_id_recorded_at_idx ON public.gps_points_2026_12 USING btree (user_id, recorded_at);


--
-- Name: gps_points_2027_01_user_id_recorded_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX gps_points_2027_01_user_id_recorded_at_idx ON public.gps_points_2027_01 USING btree (user_id, recorded_at);


--
-- Name: gps_points_2027_02_user_id_recorded_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX gps_points_2027_02_user_id_recorded_at_idx ON public.gps_points_2027_02 USING btree (user_id, recorded_at);


--
-- Name: gps_points_2027_03_user_id_recorded_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX gps_points_2027_03_user_id_recorded_at_idx ON public.gps_points_2027_03 USING btree (user_id, recorded_at);


--
-- Name: gps_points_default_user_id_recorded_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX gps_points_default_user_id_recorded_at_idx ON public.gps_points_default USING btree (user_id, recorded_at);


--
-- Name: idx_admin_areas_geom; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_admin_areas_geom ON public.admin_areas USING gist (geom);


--
-- Name: idx_stops_centroid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_stops_centroid ON public.stops USING gist (centroid);


--
-- Name: idx_submissions_end_geom; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_submissions_end_geom ON public.submissions USING gist (end_geom);


--
-- Name: idx_visit_points_geom; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_visit_points_geom ON public.visit_points USING gist (geom);


--
-- Name: idx_work_areas_geom; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_work_areas_geom ON public.work_areas USING gist (geom);


--
-- Name: ix_admin_areas_path; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_areas_path ON public.admin_areas USING btree (path);


--
-- Name: ix_admin_areas_path_pattern; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_areas_path_pattern ON public.admin_areas USING btree (path text_pattern_ops);


--
-- Name: ix_api_tokens_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_api_tokens_user_id ON public.api_tokens USING btree (user_id);


--
-- Name: ix_assignments_collector_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_assignments_collector_id ON public.assignments USING btree (collector_id);


--
-- Name: ix_assignments_collector_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_assignments_collector_status ON public.assignments USING btree (collector_id, status);


--
-- Name: ix_assignments_planned_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_assignments_planned_date ON public.assignments USING btree (planned_date);


--
-- Name: ix_assignments_visit_point_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_assignments_visit_point_id ON public.assignments USING btree (visit_point_id);


--
-- Name: ix_audit_logs_action_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_audit_logs_action_time ON public.audit_logs USING btree (action, created_at);


--
-- Name: ix_audit_logs_actor_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_audit_logs_actor_id ON public.audit_logs USING btree (actor_id);


--
-- Name: ix_audit_logs_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_audit_logs_created_at ON public.audit_logs USING btree (created_at);


--
-- Name: ix_backchecks_assigned_to; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_backchecks_assigned_to ON public.backchecks USING btree (assigned_to);


--
-- Name: ix_consents_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_consents_user_id ON public.consents USING btree (user_id);


--
-- Name: ix_device_events_occurred_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_device_events_occurred_at ON public.device_events USING btree (occurred_at);


--
-- Name: ix_device_events_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_device_events_user_id ON public.device_events USING btree (user_id);


--
-- Name: ix_device_events_user_time; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_device_events_user_time ON public.device_events USING btree (user_id, occurred_at);


--
-- Name: ix_devices_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_devices_user_id ON public.devices USING btree (user_id);


--
-- Name: ix_flag_actions_flag_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_flag_actions_flag_id ON public.flag_actions USING btree (flag_id);


--
-- Name: ix_flags_collector_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_flags_collector_date ON public.flags USING btree (collector_id, local_date);


--
-- Name: ix_flags_collector_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_flags_collector_id ON public.flags USING btree (collector_id);


--
-- Name: ix_flags_local_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_flags_local_date ON public.flags USING btree (local_date);


--
-- Name: ix_flags_rule_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_flags_rule_id ON public.flags USING btree (rule_id);


--
-- Name: ix_flags_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_flags_status ON public.flags USING btree (status);


--
-- Name: ix_flags_status_severity; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_flags_status_severity ON public.flags USING btree (status, severity);


--
-- Name: ix_form_versions_form_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_form_versions_form_id ON public.form_versions USING btree (form_id);


--
-- Name: ix_forms_campaign_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_forms_campaign_id ON public.forms USING btree (campaign_id);


--
-- Name: ix_kpis_campaign_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_kpis_campaign_id ON public.kpis USING btree (campaign_id);


--
-- Name: ix_messages_recipient_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_messages_recipient_id ON public.messages USING btree (recipient_id);


--
-- Name: ix_messages_sender_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_messages_sender_id ON public.messages USING btree (sender_id);


--
-- Name: ix_messages_sent_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_messages_sent_at ON public.messages USING btree (sent_at);


--
-- Name: ix_messages_team_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_messages_team_id ON public.messages USING btree (team_id);


--
-- Name: ix_notifications_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notifications_created_at ON public.notifications USING btree (created_at);


--
-- Name: ix_notifications_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notifications_status ON public.notifications USING btree (status);


--
-- Name: ix_notifications_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_notifications_user_id ON public.notifications USING btree (user_id);


--
-- Name: ix_refresh_tokens_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_refresh_tokens_user_id ON public.refresh_tokens USING btree (user_id);


--
-- Name: ix_routes_planned_local_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_routes_planned_local_date ON public.routes_planned USING btree (local_date);


--
-- Name: ix_routes_planned_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_routes_planned_user_id ON public.routes_planned USING btree (user_id);


--
-- Name: ix_shifts_started_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_shifts_started_at ON public.shifts USING btree (started_at);


--
-- Name: ix_shifts_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_shifts_user_id ON public.shifts USING btree (user_id);


--
-- Name: ix_stops_local_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_stops_local_date ON public.stops USING btree (local_date);


--
-- Name: ix_stops_user_date; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_stops_user_date ON public.stops USING btree (user_id, local_date);


--
-- Name: ix_stops_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_stops_user_id ON public.stops USING btree (user_id);


--
-- Name: ix_submission_media_submission_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_submission_media_submission_id ON public.submission_media USING btree (submission_id);


--
-- Name: ix_submissions_assignment_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_submissions_assignment_id ON public.submissions USING btree (assignment_id);


--
-- Name: ix_submissions_ended_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_submissions_ended_at ON public.submissions USING btree (ended_at);


--
-- Name: ix_submissions_form_version_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_submissions_form_version_id ON public.submissions USING btree (form_version_id);


--
-- Name: ix_submissions_user_ended; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_submissions_user_ended ON public.submissions USING btree (user_id, ended_at);


--
-- Name: ix_submissions_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_submissions_user_id ON public.submissions USING btree (user_id);


--
-- Name: ix_submissions_visit_point_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_submissions_visit_point_id ON public.submissions USING btree (visit_point_id);


--
-- Name: ix_team_members_team_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_team_members_team_id ON public.team_members USING btree (team_id);


--
-- Name: ix_team_members_user_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_team_members_user_id ON public.team_members USING btree (user_id);


--
-- Name: ix_visit_points_admin_area_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_visit_points_admin_area_id ON public.visit_points USING btree (admin_area_id);


--
-- Name: ix_visit_points_campaign_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_visit_points_campaign_id ON public.visit_points USING btree (campaign_id);


--
-- Name: ix_work_areas_campaign_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_work_areas_campaign_id ON public.work_areas USING btree (campaign_id);


--
-- Name: ix_work_areas_collector_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_work_areas_collector_id ON public.work_areas USING btree (collector_id);


--
-- Name: gps_points_2026_11_pkey; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.gps_points_pkey ATTACH PARTITION public.gps_points_2026_11_pkey;


--
-- Name: gps_points_2026_11_user_id_recorded_at_idx; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.ix_gps_points_user_time ATTACH PARTITION public.gps_points_2026_11_user_id_recorded_at_idx;


--
-- Name: gps_points_2026_12_pkey; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.gps_points_pkey ATTACH PARTITION public.gps_points_2026_12_pkey;


--
-- Name: gps_points_2026_12_user_id_recorded_at_idx; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.ix_gps_points_user_time ATTACH PARTITION public.gps_points_2026_12_user_id_recorded_at_idx;


--
-- Name: gps_points_2027_01_pkey; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.gps_points_pkey ATTACH PARTITION public.gps_points_2027_01_pkey;


--
-- Name: gps_points_2027_01_user_id_recorded_at_idx; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.ix_gps_points_user_time ATTACH PARTITION public.gps_points_2027_01_user_id_recorded_at_idx;


--
-- Name: gps_points_2027_02_pkey; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.gps_points_pkey ATTACH PARTITION public.gps_points_2027_02_pkey;


--
-- Name: gps_points_2027_02_user_id_recorded_at_idx; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.ix_gps_points_user_time ATTACH PARTITION public.gps_points_2027_02_user_id_recorded_at_idx;


--
-- Name: gps_points_2027_03_pkey; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.gps_points_pkey ATTACH PARTITION public.gps_points_2027_03_pkey;


--
-- Name: gps_points_2027_03_user_id_recorded_at_idx; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.ix_gps_points_user_time ATTACH PARTITION public.gps_points_2027_03_user_id_recorded_at_idx;


--
-- Name: gps_points_default_pkey; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.gps_points_pkey ATTACH PARTITION public.gps_points_default_pkey;


--
-- Name: gps_points_default_user_id_recorded_at_idx; Type: INDEX ATTACH; Schema: public; Owner: -
--

ALTER INDEX public.ix_gps_points_user_time ATTACH PARTITION public.gps_points_default_user_id_recorded_at_idx;


--
-- Name: admin_areas admin_areas_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_areas
    ADD CONSTRAINT admin_areas_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.admin_areas(id);


--
-- Name: api_tokens api_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.api_tokens
    ADD CONSTRAINT api_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: assignments assignments_assigned_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assignments
    ADD CONSTRAINT assignments_assigned_by_fkey FOREIGN KEY (assigned_by) REFERENCES public.users(id);


--
-- Name: assignments assignments_collector_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assignments
    ADD CONSTRAINT assignments_collector_id_fkey FOREIGN KEY (collector_id) REFERENCES public.users(id);


--
-- Name: assignments assignments_visit_point_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.assignments
    ADD CONSTRAINT assignments_visit_point_id_fkey FOREIGN KEY (visit_point_id) REFERENCES public.visit_points(id);


--
-- Name: backchecks backchecks_assigned_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_assigned_to_fkey FOREIGN KEY (assigned_to) REFERENCES public.users(id);


--
-- Name: backchecks backchecks_assignment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_assignment_id_fkey FOREIGN KEY (assignment_id) REFERENCES public.assignments(id);


--
-- Name: backchecks backchecks_backcheck_submission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_backcheck_submission_id_fkey FOREIGN KEY (backcheck_submission_id) REFERENCES public.submissions(id);


--
-- Name: backchecks backchecks_flag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_flag_id_fkey FOREIGN KEY (flag_id) REFERENCES public.flags(id);


--
-- Name: backchecks backchecks_original_collector_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_original_collector_id_fkey FOREIGN KEY (original_collector_id) REFERENCES public.users(id);


--
-- Name: backchecks backchecks_original_submission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_original_submission_id_fkey FOREIGN KEY (original_submission_id) REFERENCES public.submissions(id);


--
-- Name: backchecks backchecks_requested_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_requested_by_fkey FOREIGN KEY (requested_by) REFERENCES public.users(id);


--
-- Name: backchecks backchecks_visit_point_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.backchecks
    ADD CONSTRAINT backchecks_visit_point_id_fkey FOREIGN KEY (visit_point_id) REFERENCES public.visit_points(id);


--
-- Name: campaigns campaigns_organisation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.campaigns
    ADD CONSTRAINT campaigns_organisation_id_fkey FOREIGN KEY (organisation_id) REFERENCES public.organisations(id);


--
-- Name: collector_day_summaries collector_day_summaries_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.collector_day_summaries
    ADD CONSTRAINT collector_day_summaries_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: consents consents_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.consents
    ADD CONSTRAINT consents_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: device_events device_events_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.device_events
    ADD CONSTRAINT device_events_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: devices devices_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.devices
    ADD CONSTRAINT devices_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: flag_actions flag_actions_actor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flag_actions
    ADD CONSTRAINT flag_actions_actor_id_fkey FOREIGN KEY (actor_id) REFERENCES public.users(id);


--
-- Name: flag_actions flag_actions_flag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flag_actions
    ADD CONSTRAINT flag_actions_flag_id_fkey FOREIGN KEY (flag_id) REFERENCES public.flags(id) ON DELETE CASCADE;


--
-- Name: flags flags_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flags
    ADD CONSTRAINT flags_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.campaigns(id);


--
-- Name: flags flags_collector_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flags
    ADD CONSTRAINT flags_collector_id_fkey FOREIGN KEY (collector_id) REFERENCES public.users(id);


--
-- Name: flags flags_resolved_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.flags
    ADD CONSTRAINT flags_resolved_by_fkey FOREIGN KEY (resolved_by) REFERENCES public.users(id);


--
-- Name: form_versions form_versions_form_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.form_versions
    ADD CONSTRAINT form_versions_form_id_fkey FOREIGN KEY (form_id) REFERENCES public.forms(id) ON DELETE CASCADE;


--
-- Name: form_versions form_versions_published_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.form_versions
    ADD CONSTRAINT form_versions_published_by_fkey FOREIGN KEY (published_by) REFERENCES public.users(id);


--
-- Name: forms forms_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.forms
    ADD CONSTRAINT forms_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.campaigns(id);


--
-- Name: heartbeats heartbeats_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.heartbeats
    ADD CONSTRAINT heartbeats_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: integration_states integration_states_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.integration_states
    ADD CONSTRAINT integration_states_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.campaigns(id) ON DELETE CASCADE;


--
-- Name: kpis kpis_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.kpis
    ADD CONSTRAINT kpis_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.campaigns(id);


--
-- Name: kpis kpis_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.kpis
    ADD CONSTRAINT kpis_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: kpis kpis_form_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.kpis
    ADD CONSTRAINT kpis_form_id_fkey FOREIGN KEY (form_id) REFERENCES public.forms(id) ON DELETE CASCADE;


--
-- Name: messages messages_flag_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_flag_id_fkey FOREIGN KEY (flag_id) REFERENCES public.flags(id);


--
-- Name: messages messages_recipient_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_recipient_id_fkey FOREIGN KEY (recipient_id) REFERENCES public.users(id);


--
-- Name: messages messages_sender_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_sender_id_fkey FOREIGN KEY (sender_id) REFERENCES public.users(id);


--
-- Name: messages messages_team_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id);


--
-- Name: notifications notifications_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: refresh_tokens refresh_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: routes_planned routes_planned_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.routes_planned
    ADD CONSTRAINT routes_planned_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: shifts shifts_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shifts
    ADD CONSTRAINT shifts_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id);


--
-- Name: shifts shifts_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shifts
    ADD CONSTRAINT shifts_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: stops stops_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.stops
    ADD CONSTRAINT stops_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: stops stops_visit_point_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.stops
    ADD CONSTRAINT stops_visit_point_id_fkey FOREIGN KEY (visit_point_id) REFERENCES public.visit_points(id);


--
-- Name: submission_media submission_media_submission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submission_media
    ADD CONSTRAINT submission_media_submission_id_fkey FOREIGN KEY (submission_id) REFERENCES public.submissions(id) ON DELETE CASCADE;


--
-- Name: submissions submissions_assignment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submissions
    ADD CONSTRAINT submissions_assignment_id_fkey FOREIGN KEY (assignment_id) REFERENCES public.assignments(id);


--
-- Name: submissions submissions_device_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submissions
    ADD CONSTRAINT submissions_device_id_fkey FOREIGN KEY (device_id) REFERENCES public.devices(id);


--
-- Name: submissions submissions_form_version_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submissions
    ADD CONSTRAINT submissions_form_version_id_fkey FOREIGN KEY (form_version_id) REFERENCES public.form_versions(id);


--
-- Name: submissions submissions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submissions
    ADD CONSTRAINT submissions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: submissions submissions_visit_point_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.submissions
    ADD CONSTRAINT submissions_visit_point_id_fkey FOREIGN KEY (visit_point_id) REFERENCES public.visit_points(id);


--
-- Name: team_members team_members_team_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_team_id_fkey FOREIGN KEY (team_id) REFERENCES public.teams(id) ON DELETE CASCADE;


--
-- Name: team_members team_members_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.team_members
    ADD CONSTRAINT team_members_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: teams teams_admin_area_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_admin_area_id_fkey FOREIGN KEY (admin_area_id) REFERENCES public.admin_areas(id);


--
-- Name: teams teams_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.teams
    ADD CONSTRAINT teams_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.campaigns(id);


--
-- Name: user_area_access user_area_access_admin_area_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_area_access
    ADD CONSTRAINT user_area_access_admin_area_id_fkey FOREIGN KEY (admin_area_id) REFERENCES public.admin_areas(id);


--
-- Name: user_area_access user_area_access_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.user_area_access
    ADD CONSTRAINT user_area_access_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: users users_organisation_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_organisation_id_fkey FOREIGN KEY (organisation_id) REFERENCES public.organisations(id);


--
-- Name: visit_points visit_points_admin_area_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.visit_points
    ADD CONSTRAINT visit_points_admin_area_id_fkey FOREIGN KEY (admin_area_id) REFERENCES public.admin_areas(id);


--
-- Name: visit_points visit_points_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.visit_points
    ADD CONSTRAINT visit_points_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.campaigns(id);


--
-- Name: work_area_presence work_area_presence_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.work_area_presence
    ADD CONSTRAINT work_area_presence_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: work_areas work_areas_campaign_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.work_areas
    ADD CONSTRAINT work_areas_campaign_id_fkey FOREIGN KEY (campaign_id) REFERENCES public.campaigns(id);


--
-- Name: work_areas work_areas_collector_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.work_areas
    ADD CONSTRAINT work_areas_collector_id_fkey FOREIGN KEY (collector_id) REFERENCES public.users(id);


--
-- Name: work_areas work_areas_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.work_areas
    ADD CONSTRAINT work_areas_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- PostgreSQL database dump complete
--

\unrestrict uhZxfG6RBJH3AlXnsXx9tYYI9cVOIVOO0PcsO2sNtoHGMmmojiXw3XLRpyHE3gk

