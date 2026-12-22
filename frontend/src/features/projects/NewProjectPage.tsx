import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../services/api";

interface Props {
  onProjectCreated: (projectId: string) => void;
  onCreateDemo: () => void;
}

export const NewProjectPage: React.FC<Props> = ({ onProjectCreated, onCreateDemo }) => {
  const navigate = useNavigate();
  const [name, setName] = useState("Industrial Plant Distribution Upgrade");
  const [description, setDescription] = useState("");
  const [installationType, setInstallationType] = useState("industrial_manufacturing");
  const [jurisdiction, setJurisdiction] = useState("IEC");
  const [frequencyHz, setFrequencyHz] = useState(50);
  const [mvKv, setMvKv] = useState(11.0);
  const [lvKv, setLvKv] = useState(0.415);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError("Project name is required.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const proj = await api.createProject({
        name,
        description,
        installation_type: installationType,
        standards_jurisdiction: jurisdiction,
        frequency_hz: frequencyHz,
        nominal_voltage_kv: mvKv,
        lv_voltage_kv: lvKv,
      });
      onProjectCreated(proj.id);
      navigate("/requirements");
    } catch (err: any) {
      setError(err.message || "Failed to create project.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-bold">New Engineering Project</h1>
          <p className="text-xs text-slate-400">Initialize a three-phase industrial distribution design project.</p>
        </div>
        <button onClick={onCreateDemo} className="px-3 py-1.5 rounded bg-sky-600 hover:bg-sky-500 text-white text-xs font-medium">
          Seed 2 MW Demo Project
        </button>
      </div>

      {error && <div className="p-3 rounded border border-red-800 bg-red-950/60 text-xs text-red-200">{error}</div>}

      <form onSubmit={handleSubmit} className="p-5 rounded border border-slate-800 bg-slate-900/60 space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">Project Name *</label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            className="w-full px-3 py-2 rounded border border-slate-700 bg-slate-950 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">Engineering Scope & Description</label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={3}
            placeholder="Describe facility electrical scope, critical loads, and operational goals..."
            className="w-full px-3 py-2 rounded border border-slate-700 bg-slate-950 text-sm"
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Installation Type</label>
            <select value={installationType} onChange={(e) => setInstallationType(e.target.value)} className="w-full px-3 py-2 rounded border border-slate-700 bg-slate-950 text-sm">
              <option value="industrial_manufacturing">Industrial Manufacturing</option>
              <option value="process_plant">Continuous Process Plant</option>
              <option value="data_facility">Industrial Data / Cleanroom Facility</option>
              <option value="logistics_hub">Automated Logistics & EV Depot</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Standards Jurisdiction</label>
            <select value={jurisdiction} onChange={(e) => setJurisdiction(e.target.value)} className="w-full px-3 py-2 rounded border border-slate-700 bg-slate-950 text-sm">
              <option value="IEC">IEC (IEC 60364 / 60909 / 60947)</option>
              <option value="IS">BIS / IS 732 + IEC</option>
              <option value="IEEE">IEEE / ANSI (60 Hz)</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Frequency (Hz)</label>
            <input type="number" value={frequencyHz} onChange={(e) => setFrequencyHz(Number(e.target.value))} className="w-full px-3 py-2 rounded border border-slate-700 bg-slate-950 text-sm font-mono" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Utility MV (kV)</label>
            <input type="number" step="0.1" value={mvKv} onChange={(e) => setMvKv(Number(e.target.value))} className="w-full px-3 py-2 rounded border border-slate-700 bg-slate-950 text-sm font-mono" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">LV Distribution (kV)</label>
            <input type="number" step="0.005" value={lvKv} onChange={(e) => setLvKv(Number(e.target.value))} className="w-full px-3 py-2 rounded border border-slate-700 bg-slate-950 text-sm font-mono" />
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="px-4 py-2 rounded bg-sky-600 hover:bg-sky-500 text-white text-sm font-medium"
        >
          {submitting ? "Creating..." : "Create Project & Open Requirements Studio"}
        </button>
      </form>
    </div>
  );
};
