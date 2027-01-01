import 'dart:math' as math;

import 'package:flutter/semantics.dart';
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
    if (media.size.width < railFrom) {
      return Scaffold(
        body: body,
        bottomNavigationBar: BottomTabs(tabs: tabs, selected: selected, onSelected: onSelected),
      );
    }
    final rail = MediaQuery(
      data: media.copyWith(textScaler: railLabelScaler(context, [for (final tab in tabs) tab.label])),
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

/// The tabs at the bottom of a phone. It looks like Material's `NavigationBar`, which gives every tab the same width:
/// with the manager's five tabs "Powiadomienia" would break in the middle of the word while "Urlopy" had room to
/// spare. Here a tab is as wide as its label needs ([bottomTabLayout]).
class BottomTabs extends StatelessWidget {
  const BottomTabs({super.key, required this.tabs, required this.selected, required this.onSelected});

  final List<AppTab> tabs;
  final int selected;
  final ValueChanged<int> onSelected;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.surface,
      child: SafeArea(
        top: false,
        // A little room at both edges, so the outer labels ("Oddane zmiany") do not touch the phone's frame.
        minimum: const EdgeInsets.symmetric(horizontal: 8),
        child: Semantics(
          role: SemanticsRole.tabBar,
          explicitChildNodes: true,
          container: true,
          child: SizedBox(
            height: 80,
            child: LayoutBuilder(
              builder: (context, box) {
                final layout = bottomTabLayout(context, [for (final tab in tabs) tab.label], box.maxWidth);
                return MediaQuery(
                  data: MediaQuery.of(context).copyWith(textScaler: layout.scaler),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      for (final (index, tab) in tabs.indexed)
                        SizedBox(
                          width: layout.widths[index],
                          child: _BottomTab(
                            tab: tab,
                            selected: index == selected,
                            place: MaterialLocalizations.of(context)
                                .tabLabel(tabIndex: index + 1, tabCount: tabs.length),
                            onTap: () => onSelected(index),
                          ),
                        ),
                    ],
                  ),
                );
              },
            ),
          ),
        ),
      ),
    );
  }
}

class _BottomTab extends StatelessWidget {
  const _BottomTab({required this.tab, required this.selected, required this.place, required this.onTap});

  final AppTab tab;
  final bool selected;

  /// "Karta 1 z 5", for a screen reader.
  final String place;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = NavigationBarTheme.of(context);
    final states = {if (selected) WidgetState.selected};
    return MergeSemantics(
      child: Semantics(
        role: SemanticsRole.tab,
        selected: selected,
        button: true,
        child: Stack(
          fit: StackFit.expand,
          children: [
            InkWell(
              onTap: onTap,
              customBorder: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg)),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    width: 64,
                    height: 32,
                    margin: const EdgeInsets.symmetric(horizontal: 2),
                    alignment: Alignment.center,
                    decoration: ShapeDecoration(
                      color: selected ? theme.indicatorColor : theme.indicatorColor?.withValues(alpha: 0),
                      shape: const StadiumBorder(),
                    ),
                    child: IconTheme.merge(
                      data: theme.iconTheme?.resolve(states) ?? const IconThemeData(),
                      child: selected ? tab.selectedIcon : tab.icon,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(tab.label, textAlign: TextAlign.center, style: theme.labelTextStyle?.resolve(states)),
                ],
              ),
            ),
            Semantics(label: place),
          ],
        ),
      ),
    );
  }
}

const _labelStyle = TextStyle(fontFamily: appFont, fontSize: 12, fontWeight: FontWeight.w600);

/// How wide each tab of the bar at the bottom is in [room], and how big the labels are. The labels grow with the
/// phone's text size, but only as far as all of them fit next to each other, so none breaks in the middle of a word.
/// On a very narrow phone they may get a little smaller than normal (85%) rather than be cut. What is left goes to
/// the narrowest tabs first, so the tabs are as even as the labels let them be.
({TextScaler scaler, List<double> widths}) bottomTabLayout(BuildContext context, List<String> labels, double room) {
  const edges = 12.0;
  double width(String label, TextScaler scaler) => textWidth(context, label, _labelStyle, scaler: scaler);
  final plain = labels.fold(0.0, (sum, label) => sum + width(label, TextScaler.noScaling));
  final most = math.max(0.85, (room - edges * labels.length) / plain);
  final scaler = MediaQuery.textScalerOf(context).clamp(minScaleFactor: 0.85, maxScaleFactor: most);
  final needed = [for (final label in labels) width(label, scaler) + edges];
  final total = needed.fold(0.0, (sum, width) => sum + width);
  // Narrower than any phone: every tab gives up the same share.
  if (total >= room) return (scaler: scaler, widths: [for (final width in needed) width * room / total]);
  // The tabs wider than an even share keep what they need; the others share the rest evenly.
  final wide = <int>{};
  var even = room / labels.length;
  while (true) {
    final more = [
      for (final (i, width) in needed.indexed)
        if (!wide.contains(i) && width > even) i,
    ];
    if (more.isEmpty) break;
    wide.addAll(more);
    even = (room - wide.fold(0.0, (sum, i) => sum + needed[i])) / (labels.length - wide.length);
  }
  return (scaler: scaler, widths: [for (final (i, width) in needed.indexed) wide.contains(i) ? width : even]);
}

/// The labels of the bar at the left edge grow with the phone's text size, but only as far as the longest word
/// ("Powiadomienia") still fits it; the words of one label go on two lines.
TextScaler railLabelScaler(BuildContext context, List<String> labels) =>
    // A little room stays at the edges.
    scalerThatFits(context, [for (final label in labels) ...label.split(' ')], _labelStyle, railWidth - 12);
