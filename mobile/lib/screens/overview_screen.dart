import 'package:flutter/material.dart';

import '../api.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/async_states.dart';
import '../widgets/incident_card.dart';
import '../widgets/stat_card.dart';
import 'day_screen.dart';
import 'incident_screen.dart';

class _Dashboard {
  final Summary summary;
  final List<DaySummary> days;
  final List<Incident> recent;
  _Dashboard(this.summary, this.days, this.recent);
}

/// The landing dashboard — stats, latest incidents, and a by-day list.
/// Mirrors the Flask index page.
class OverviewScreen extends StatefulWidget {
  final ApiClient api;
  final VoidCallback onOpenSettings;

  const OverviewScreen({
    super.key,
    required this.api,
    required this.onOpenSettings,
  });

  @override
  State<OverviewScreen> createState() => _OverviewScreenState();
}

class _OverviewScreenState extends State<OverviewScreen> {
  late Future<_Dashboard> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<_Dashboard> _load() async {
    final results = await Future.wait([
      widget.api.summary(),
      widget.api.days(),
      widget.api.incidents(limit: 8),
    ]);
    return _Dashboard(
      results[0] as Summary,
      results[1] as List<DaySummary>,
      results[2] as List<Incident>,
    );
  }

  Future<void> _reload() async {
    // Block body so the closure returns void — an arrow body would return the
    // Future from the assignment, which setState() rejects.
    setState(() {
      _future = _load();
    });
    await _future;
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        titleSpacing: 20,
        title: Row(
          children: [
            Container(
              width: 12,
              height: 12,
              decoration: const BoxDecoration(
                  color: AppColors.primary, shape: BoxShape.circle),
            ),
            const SizedBox(width: 8),
            const Text('Driver Monitor',
                style: TextStyle(fontWeight: FontWeight.w600, fontSize: 18)),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.settings_outlined),
            tooltip: 'Server settings',
            onPressed: widget.onOpenSettings,
          ),
        ],
      ),
      body: RefreshIndicator(
        color: AppColors.primary,
        onRefresh: _reload,
        child: FutureBuilder<_Dashboard>(
          future: _future,
          builder: (context, snap) {
            if (snap.connectionState == ConnectionState.waiting) {
              return const LoadingView();
            }
            if (snap.hasError) {
              return ListView(children: [
                ErrorView(message: '${snap.error}', onRetry: _reload),
              ]);
            }
            return _content(snap.data!);
          },
        ),
      ),
    );
  }

  Widget _content(_Dashboard data) {
    final s = data.summary;
    return ListView(
      padding: const EdgeInsets.fromLTRB(20, 12, 20, 32),
      children: [
        const Text('Incident overview',
            style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        const Text('Fatigue & intoxication events on this vehicle.',
            style: TextStyle(color: AppColors.muted, fontSize: 15)),
        const SizedBox(height: 20),
        GridView.count(
          crossAxisCount: 2,
          crossAxisSpacing: 16,
          mainAxisSpacing: 16,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          mainAxisExtent: 108,
          children: [
            StatCard(value: '${s.total}', label: 'Total incidents'),
            StatCard(value: '${s.today}', label: 'Today'),
            StatCard(value: '${s.fatigue}', label: 'Fatigue alerts', accent: true),
            StatCard(value: '${s.intoxication}', label: 'Intoxication', accent: true),
          ],
        ),
        if (data.recent.isNotEmpty) ...[
          const _SectionHead('Latest'),
          SizedBox(
            height: 218,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: data.recent.length,
              separatorBuilder: (_, _) => const SizedBox(width: 14),
              itemBuilder: (context, i) => SizedBox(
                width: 200,
                child: IncidentCard(
                  incident: data.recent[i],
                  api: widget.api,
                  onTap: () => _openIncident(data.recent[i]),
                ),
              ),
            ),
          ),
        ],
        const _SectionHead('By day'),
        if (data.days.isEmpty)
          const EmptyView(
              message:
                  'No incidents recorded yet. They will appear here as they happen.')
        else
          ...data.days.map((d) => _dayCard(d)),
      ],
    );
  }

  Widget _dayCard(DaySummary d) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: InkWell(
        borderRadius: BorderRadius.circular(AppRadius.md),
        onTap: () => Navigator.of(context).push(
          MaterialPageRoute(
              builder: (_) => DayScreen(api: widget.api, day: d.day)),
        ),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 18),
          decoration: BoxDecoration(
            border: Border.all(color: AppColors.hairline),
            borderRadius: BorderRadius.circular(AppRadius.md),
          ),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(d.day,
                        style: const TextStyle(
                            fontWeight: FontWeight.w600, fontSize: 16)),
                    const SizedBox(height: 6),
                    Text(
                      '${d.total} incident${d.total == 1 ? '' : 's'} · last ${d.lastClock}',
                      style:
                          const TextStyle(color: AppColors.muted, fontSize: 14),
                    ),
                  ],
                ),
              ),
              const Icon(Icons.chevron_right, color: AppColors.mutedSoft),
            ],
          ),
        ),
      ),
    );
  }

  void _openIncident(Incident incident) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => IncidentScreen(api: widget.api, incident: incident),
      ),
    );
  }
}

class _SectionHead extends StatelessWidget {
  final String text;
  const _SectionHead(this.text);

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 28, bottom: 12),
        child: Text(text,
            style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
      );
}
