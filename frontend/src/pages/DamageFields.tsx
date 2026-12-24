import { Input } from '../components/Input';
import { label } from '../components/labels';
import { Select } from '../components/Select';
import { DAMAGE_AREAS, DAMAGE_SEVERITIES, type DamageErrors, type DamageForm } from './handover';

/** Area, severity and description of one damage: in the return checklist and in a report outside a handover. */
export function DamageFields({ damage, errors, onChange }: { damage: DamageForm; errors?: DamageErrors; onChange: (patch: Partial<DamageForm>) => void }) {
  return (
    <>
      <Select label="Area" error={errors?.area} value={damage.area} onChange={(e) => onChange({ area: e.target.value as DamageForm['area'] })}>
        <option value="">Select area</option>
        {DAMAGE_AREAS.map((area) => (
          <option key={area} value={area}>
            {label(area)}
          </option>
        ))}
      </Select>
      <Select
        label="Severity"
        helper="A severe damage takes the vehicle out of service."
        error={errors?.severity}
        value={damage.severity}
        onChange={(e) => onChange({ severity: e.target.value as DamageForm['severity'] })}
      >
        <option value="">Select severity</option>
        {DAMAGE_SEVERITIES.map((severity) => (
          <option key={severity} value={severity}>
            {label(severity)}
          </option>
        ))}
      </Select>
      <Input
        className="md:col-span-2"
        label="Description"
        helper="3–500 characters"
        maxLength={500}
        error={errors?.description}
        value={damage.description}
        onChange={(e) => onChange({ description: e.target.value })}
      />
    </>
  );
}
