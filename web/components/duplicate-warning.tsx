import type { DuplicateGroup } from "@/lib/videos";
import { AlertTriangleIcon } from "./icons";

export function DuplicateWarning({ groups }: { groups: DuplicateGroup[] }) {
  if (groups.length === 0) return null;
  const visibleGroups = groups.slice(0, 4);
  return (
    <section className="duplicate-banner" role="alert" aria-live="polite">
      <div className="duplicate-heading">
        <span className="duplicate-icon"><AlertTriangleIcon /></span>
        <div>
          <h2>সম্ভাব্য ডুপ্লিকেট এন্ট্রি</h2>
          <p>একই পর্বনম্বর বা শিরোনাম একাধিকবার পাওয়া গেছে। আপলোডের আগে এন্ট্রিগুলো পর্যালোচনা করুন।</p>
        </div>
        <span className="duplicate-count">{groups.length}</span>
      </div>
      <ul className="duplicate-list">
        {visibleGroups.map((group) => (
          <li key={`${group.kind}-${group.key}`}>
            <span className="duplicate-kind">{group.kind === "episode" ? "Episode" : "Title"}</span>
            <span className="duplicate-label">{group.label}</span>
            <span className="duplicate-occurrences">{group.videos.length} entries</span>
          </li>
        ))}
      </ul>
      {groups.length > visibleGroups.length ? <p className="duplicate-more">+{groups.length - visibleGroups.length} আরও গ্রুপ</p> : null}
    </section>
  );
}
