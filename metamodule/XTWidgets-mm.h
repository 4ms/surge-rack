/*
 * SurgeXT for VCV Rack - a Surge Synth Team product
 *
 * Helpers/classes for MetaModule build
 *
 * Copyright 2019 - 2024, Various authors, as described in the github
 * transaction log.
 *
 * Surge XT for VCV Rack is released under the GNU General Public License
 * 3.0 or later (GPL-3.0-or-later). A copy of the license is in this
 * repository in the file "LICENSE" or at:
 *
 * or at https://www.gnu.org/licenses/gpl-3.0.en.html
 *
 * All source for Surge XT for VCV Rack is available at
 * https://github.com/surge-synthesizer/surge-rack/
 */


#pragma once

// Widgets used only on the MetaModule. Included at the end of XTWidgets.h.

#include "XTWidgets.h"

namespace sst::surgext_rack::widgets
{
// A graphic display around a knob or slider, which draws the ring (or bars) of its mod depth
// knob (a ModRingKnob, or a VerticalSliderModulator) for the Mod button that's on (the mod depth
// knobs are invisible)
template <typename ModKnob> struct ModArcDisplay : CachedGraphicDisplay
{
    modules::XTModule *module{nullptr};
    std::array<ModKnob *, modules::XTModule::numModButtons> rings{};

    // The mod depths at the last step, to see which one changed
    std::array<float, modules::XTModule::numModButtons> lastDepths{};
    bool haveLastDepths{false};

    ModArcDisplay(modules::XTModule *module, const rack::Vec &center, const rack::Vec &size)
        : module(module)
    {
        box.size = size;
        box.pos = center.minus(size.div(2));
    }

    void stepDisplay() override
    {
        if (module)
        {
            showChangedModDepth();
            module->stepModButtons();
        }
        rack::widget::Widget::step();
    }

    // What draw() draws: the active Mod button, and its depth and the knob's value
    struct State
    {
        int mod{-1};
        float depth{0}, value{0};
        bool operator==(const State &) const = default;
    } state, drawnState;

    bool needsRedraw() override
    {
        state = State{};
        if (module)
        {
            auto m = module->activeModButton();
            if (m >= 0 && rings[m])
            {
                state.mod = m;
                if (auto *pq = rings[m]->getParamQuantity())
                    state.depth = pq->getValue();
                if (auto *uq = rings[m]->underlyerParamWidget->getParamQuantity())
                    state.value = uq->getValue();
            }
        }
        return state != drawnState;
    }

    void willRedraw() override { drawnState = state; }

    // Changing a mod depth (by its knob, or a mapping) turns its Mod button on, so it's shown
    // without having to turn on the Mod button first
    void showChangedModDepth()
    {
        for (int m = 0; m < modules::XTModule::numModButtons; ++m)
        {
            auto *pq = rings[m] ? rings[m]->getParamQuantity() : nullptr;
            if (!pq)
                continue;

            auto v = pq->getValue();
            if (haveLastDepths && v != lastDepths[m])
                module->params[module->modButtonParam0 + m].setValue(1.f);
            lastDepths[m] = v;
        }
        haveLastDepths = true;
    }

    void draw(const DrawArgs &args) override
    {
        if (!module)
            return;
        auto m = module->activeModButton();
        if (m >= 0 && rings[m])
            rings[m]->drawWidget(args.vg);
    }
};

// The Mod 1-4 buttons, which are params on MetaModule (see XTModule::config)
struct ModToggleParamButton : rack::app::SvgSwitch, style::StyleParticipant
{
    ModToggleParamButton()
    {
        auto compDir = style()->skinAssetDir() + "/components";
        addFrame(rack::Svg::load(rack::asset::plugin(pluginInstance, compDir + "/mod-button.svg")));
        addFrame(
            rack::Svg::load(rack::asset::plugin(pluginInstance, compDir + "/mod-button-on.svg")));
    }

    void onStyleChanged() override {}
};

// Chow's Flip button, drawn like the Mod buttons. In Rack it's a GlowOverlayHoverButton, which
// draws itself, so the MetaModule wouldn't draw it at all.
struct ToggleParamButton : ModToggleParamButton
{
};

// The MetaModule draws an LCD as one graphic display (or two, see addLCDDisplays()): the
// LCDBackground and the widgets on it.
// Those stay children of the module widget (params must, for their positions), so this draws
// them without owning them.
struct LCDDisplay : public CachedGraphicDisplay
{
    std::vector<rack::widget::Widget *> layers;

    explicit LCDDisplay(LCDBackground *bg)
    {
        box = bg->box;
        layers.push_back(bg);
    }

    // The firmware's Widget::step() doesn't step the children, so the module widget doesn't
    // step these (and the plots compute their curves in step())
    void stepDisplay() override
    {
        for (auto *w : layers)
            w->step();
    }

    // As in Rack, the layers draw in BufferedDrawFunctionWidgets, which they set dirty (in
    // step()) when they change. But the firmware's ParamWidget doesn't send ChangeEvents, so
    // the LCD params' values are compared too, as are which widgets are visible and what the
    // widgets that draw directly (HasDrawState) draw.
    std::vector<float> state, drawnState;

    bool needsRedraw() override
    {
        state.clear();
        bool dirty = false;
        for (auto *w : layers)
            addState(w, dirty);
        return dirty || state != drawnState;
    }

    void addState(rack::widget::Widget *w, bool &dirty)
    {
        state.push_back(w->isVisible());
        if (!w->isVisible())
            return;

        if (auto *fb = dynamic_cast<rack::widget::FramebufferWidget *>(w))
            dirty = dirty || fb->dirty;
        if (auto *pw = dynamic_cast<rack::app::ParamWidget *>(w))
            if (auto *pq = pw->getParamQuantity())
                state.push_back(pq->getValue());
        if (auto *ds = dynamic_cast<HasDrawState *>(w))
            ds->addDrawState(state);

        for (auto *c : w->children)
            addState(c, dirty);
    }

    void willRedraw() override
    {
        drawnState = state;
        // (Before drawing, so a layer that sets itself dirty while drawing is redrawn)
        for (auto *w : layers)
            clearDirty(w);
    }

    static void clearDirty(rack::widget::Widget *w)
    {
        if (auto *fb = dynamic_cast<rack::widget::FramebufferWidget *>(w))
            fb->dirty = false;
        for (auto *c : w->children)
            clearDirty(c);
    }

    void draw(const DrawArgs &args) override { drawLayers(args, 0); }
    void drawLayer(const DrawArgs &args, int layer) override { drawLayers(args, layer); }

    void drawLayers(const DrawArgs &args, int layer)
    {
        for (auto *w : layers)
        {
            if (!w->isVisible())
                continue;

            auto childArgs = args;
            childArgs.clipBox = w->box.zeroPos();
            nvgSave(args.vg);
            nvgTranslate(args.vg, w->box.pos.x - box.pos.x, w->box.pos.y - box.pos.y);

            // The firmware's ParamWidget::draw() doesn't draw its children, which is where
            // the LCD params draw their text
            bool isParam = dynamic_cast<rack::app::ParamWidget *>(w) != nullptr;
            if (layer == 0)
                isParam ? w->rack::widget::Widget::draw(childArgs) : w->draw(childArgs);
            else
                isParam ? w->rack::widget::Widget::drawLayer(childArgs, layer)
                        : w->drawLayer(childArgs, layer);

            nvgRestore(args.vg);
        }
    }
};

// A module widget that sets its panel SVG to the module's faceplate, res/faceplates/<slug>.svg
// (the faceplate PNG is at faceplates/<slug>.png in the plugin). The modules draw their panels,
// so they don't set one, and older firmware (v2.4 and earlier) finds the faceplate from the panel
// SVG only.
// The panel is set last, so the displays the widget adds keep their indices.
template <typename W> struct WithFaceplate : W
{
    explicit WithFaceplate(typename W::M *module) : W(module)
    {
        auto *model = rack::RegisteredModel<typename W::M, WithFaceplate<W>>::model;
        if (!model)
            return;

        // Keep the widget's size: setPanel() sets it to the faceplate's
        auto size = this->box.size;
        this->setPanel(rack::Svg::load(
            rack::asset::plugin(pluginInstance, "res/faceplates/" + model->slug + ".svg")));
        this->box.size = size;
    }
};

} // namespace sst::surgext_rack::widgets
