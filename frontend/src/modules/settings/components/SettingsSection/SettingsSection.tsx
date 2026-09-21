import { DetailList } from '../../../../shared/components/DetailList/DetailList';
import type { SettingsGroup } from '../../models/settings.model';
import styles from './SettingsSection.module.css';

export function SettingsSection({ title, description, items }: SettingsGroup) {
  return (
    <section className={styles.section} aria-label={title}>
      <header>
        <h2>{title}</h2>
        <p>{description}</p>
      </header>
      <DetailList items={items} />
    </section>
  );
}
