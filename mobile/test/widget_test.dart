import 'dart:convert';

import 'package:driver_monitor/api.dart';
import 'package:driver_monitor/screens/overview_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

MockClient _mock() => MockClient((request) async {
      final path = request.url.path;
      if (path == '/api/summary') {
        return http.Response(
          jsonEncode({
            'total': 3,
            'today': 1,
            'fatigue': 2,
            'intoxication': 1,
            'by_type': {'FATIGUE_ALERT': 2}
          }),
          200,
        );
      }
      if (path == '/api/days') {
        return http.Response(
          jsonEncode([
            {
              'day': '2026-07-01',
              'total': 3,
              'fatigue': 2,
              'intoxication': 1,
              'last_clock': '22:00:00'
            }
          ]),
          200,
        );
      }
      if (path == '/api/incidents') {
        return http.Response(jsonEncode([]), 200);
      }
      return http.Response('{}', 200);
    });

void main() {
  testWidgets('Overview renders stats and a day card', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: OverviewScreen(
          api: ApiClient('http://host:8080', client: _mock()),
          onOpenSettings: () {},
        ),
      ),
    );

    // Resolve the summary/days/incidents futures.
    await tester.pumpAndSettle();

    expect(find.text('Incident overview'), findsOneWidget);
    expect(find.text('TOTAL INCIDENTS'), findsOneWidget); // StatCard uppercases
    expect(find.text('2026-07-01'), findsOneWidget); // day card rendered
  });

  testWidgets('pull-to-refresh reloads without throwing', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: OverviewScreen(
          api: ApiClient('http://host:8080', client: _mock()),
          onOpenSettings: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Drag down to fire RefreshIndicator.onRefresh -> _reload() -> setState().
    // A regression here (arrow-body setState returning a Future) would throw.
    await tester.fling(find.byType(ListView), const Offset(0, 400), 1000);
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    expect(tester.takeException(), isNull);
    await tester.pumpAndSettle();
    expect(find.text('Incident overview'), findsOneWidget);
  });
}
