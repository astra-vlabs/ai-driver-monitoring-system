import 'package:flutter/material.dart';

import '../api.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/async_states.dart';
import '../widgets/incident_card.dart';
import 'incident_screen.dart';

/// All incidents for one day, newest first, as a screenshot grid.
class DayScreen extends StatefulWidget {
  final ApiClient api;
  final String day;

  const DayScreen({super.key, required this.api, required this.day});

  @override
  State<DayScreen> createState() => _DayScreenState();
}

class _DayScreenState extends State<DayScreen> {
  late Future<List<Incident>> _future;

  @override
  void initState() {
    super.initState();
    _future = widget.api.incidents(day: widget.day, limit: 1000);
  }

  Future<void> _reload() async {
    setState(() {
      _future = widget.api.incidents(day: widget.day, limit: 1000);
    });
    await _future;
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.day)),
      body: RefreshIndicator(
        color: AppColors.primary,
        onRefresh: _reload,
        child: FutureBuilder<List<Incident>>(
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
            final incidents = snap.data ?? [];
            if (incidents.isEmpty) {
              return ListView(
                padding: const EdgeInsets.all(20),
                children: const [EmptyView(message: 'No incidents on this day.')],
              );
            }
            return GridView.builder(
              padding: const EdgeInsets.all(16),
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                crossAxisSpacing: 16,
                mainAxisSpacing: 20,
                childAspectRatio: 0.78,
              ),
              itemCount: incidents.length,
              itemBuilder: (context, i) {
                final incident = incidents[i];
                return IncidentCard(
                  incident: incident,
                  api: widget.api,
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) =>
                          IncidentScreen(api: widget.api, incident: incident),
                    ),
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }
}
