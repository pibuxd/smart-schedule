import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// One place in the tab bar: its words, and its icons (with a badge, if any).
typedef AppTab = ({String label, Widget icon, Widget selectedIcon});

/// From this width on (a tablet, or a phone on its side) the tabs are a bar at the left edge instead of the bottom:
/// a bottom bar would be stretched across the whole width, or take a large part of a low screen.
const double railFrom = 600;

/// Width of the bar at the left edge.
const double railWidth = 96;

/// The tabs of a shell (the employee's and the manager's): at the bottom of a phone held upright (thumb reach), at the
/// left edge of a wide screen ([railFrom]). The content gets the
/// width that is left as its screen size, so `sideGutter` centres the column in the space next to the bar.
class AppTabs extends StatelessWidget {
  const AppTabs({super.key, required this.tabs, required this.selected, required this.onSelected, required this.body});

  final List<AppTab> tabs;
  final int selected;
  final ValueChanged<int> onSelected;
  final Widget body;

  @override
  Widget build(BuildContext context) {
    final media = MediaQuery.of(context);
    final labels = [for (final tab in tabs) tab.label];
    if (media.size.width < railFrom) {
      return Scaffold(
        body: body,
        bottomNavigationBar: ColoredBox(
          color: AppColors.surface,
          // A little room at both edges, so the outer labels ("Oddane zmiany") do not touch the phone's frame.
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 8),
            child: LayoutBuilder(
              // The bar's own MediaQuery (inside the Scaffold, without the status bar's padding at the top): the
              // outer one would make the bar's SafeArea add that padding above the icons.
              builder: (context, box) => MediaQuery(
                data: MediaQuery.of(context).copyWith(
                  textScaler: tabLabelScaler(context, labels, box.maxWidth.isFinite ? box.maxWidth / tabs.length : 0),
                ),
                child: NavigationBar(
                  selectedIndex: selected,
                  onDestinationSelected: onSelected,
                  destinations: [
                    for (final tab in tabs)
                      NavigationDestination(icon: tab.icon, selectedIcon: tab.selectedIcon, label: tab.label),
                  ],
                ),
              ),
            ),
          ),
        ),
      );
    }
    final rail = MediaQuery(
      data: media.copyWith(textScaler: tabLabelScaler(context, labels, railWidth)),
      child: NavigationRail(
        selectedIndex: selected,
        onDestinationSelected: onSelected,
        minWidth: railWidth,
        groupAlignment: 0,
        labelType: NavigationRailLabelType.all,
        backgroundColor: AppColors.surface,
        indicatorColor: AppColors.accentSoft,
        selectedIconTheme: const IconThemeData(size: 26, color: AppColors.accent),
        unselectedIconTheme: const IconThemeData(size: 26, color: AppColors.inkMuted),
        selectedLabelTextStyle: const TextStyle(
          fontFamily: appFont,
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: AppColors.accent,
        ),
        unselectedLabelTextStyle: const TextStyle(
          fontFamily: appFont,
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: AppColors.inkMuted,
        ),
        destinations: [
          for (final tab in tabs)
            NavigationRailDestination(
              icon: tab.icon,
              selectedIcon: tab.selectedIcon,
              label: SizedBox(
                width: railWidth - 8,
                child: Text(tab.label, textAlign: TextAlign.center, maxLines: 2),
              ),
            ),
        ],
      ),
    );
    return Scaffold(
      body: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // A low phone on its side: the bar scrolls rather than run off the screen with large text.
          ColoredBox(
            color: AppColors.surface,
            child: SafeArea(
              right: false,
              child: LayoutBuilder(
                builder: (context, box) => SingleChildScrollView(
                  child: SizedBox(height: math.max(box.maxHeight, tabs.length * 84.0 + 16), child: rail),
                ),
              ),
            ),
          ),
          const VerticalDivider(width: 1, thickness: 1),
          Expanded(
            child: LayoutBuilder(
              builder: (context, box) => MediaQuery(
                data: media.removePadding(removeLeft: true).copyWith(size: Size(box.maxWidth, media.size.height)),
                child: body,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// The tab labels grow with the phone's text size, but only as far as the longest one ("Powiadomienia") still fits
/// its tab of [tabWidth], so no label breaks in the middle of a word. On a very narrow phone they may get a little
/// smaller than normal rather than be cut.
TextScaler tabLabelScaler(BuildContext context, List<String> labels, double tabWidth) {
  final scaler = MediaQuery.textScalerOf(context);
  if (labels.isEmpty || !tabWidth.isFinite || tabWidth <= 0) return scaler;
  const style = TextStyle(fontFamily: appFont, fontSize: 12, fontWeight: FontWeight.w600);
  var widest = 0.0;
  for (final label in labels) {
    for (final word in label.split(' ')) {
      final painter = TextPainter(
        text: TextSpan(text: label.contains(' ') && tabWidth >= railWidth ? word : label, style: style),
        textDirection: TextDirection.ltr,
        maxLines: 1,
      )..layout();
      widest = math.max(widest, painter.width);
      painter.dispose();
    }
  }
  // A little room stays at the tab's edges.
  final room = tabWidth - 12;
  if (widest == 0) return scaler;
  return scaler.clamp(minScaleFactor: 0.85, maxScaleFactor: math.max(0.85, room / widest));
}
