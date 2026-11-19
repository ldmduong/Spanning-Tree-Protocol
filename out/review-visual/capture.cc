#include <QApplication>
#include <QMainWindow>
#include <QTimer>
#include <QGraphicsView>
#include <QScrollBar>
#include <cstdio>
#include "qtenv/qtenv.h"

using namespace omnetpp;
using namespace omnetpp::qtenv;

static void scheduleCapture()
{
    auto *timer = new QTimer(QApplication::instance());
    timer->setInterval(100);
    QObject::connect(timer, &QTimer::timeout, [timer] {
        auto *qtenv = getQtenv();
        if (!qtenv || qtenv->getSimulationState() != Qtenv::SIM_READY)
            return;
        const auto event = cSimulation::getActiveSimulation()->getEventNumber();
        if (event != qEnvironmentVariableIntValue("REVIEW_EXPECT_EVENT"))
            return;
        timer->stop();
        std::fprintf(stderr, "QTENV Snapshot: event=%lld t=%s\n", static_cast<long long>(event),
                     cSimulation::getActiveSimulation()->getSimTime().str().c_str());
        for (QWidget *widget : QApplication::topLevelWidgets()) {
            if (!widget->isVisible() || !qobject_cast<QMainWindow *>(widget))
                continue;
            widget->resize(1320, 930);
            QApplication::processEvents();
            std::fprintf(stderr, "QTENV Window: %s\n", qPrintable(widget->windowTitle()));
            for (QWidget *other : QApplication::topLevelWidgets())
                if (other->isVisible() && other != widget)
                    std::fprintf(stderr, "QTENV Other: %s %s\n", other->metaObject()->className(), qPrintable(other->windowTitle()));
            int index = 0;
            const QString prefix = qEnvironmentVariable("REVIEW_CAPTURE");
            for (QGraphicsView *view : widget->findChildren<QGraphicsView *>()) {
                if (view->isVisible()) {
                    std::fprintf(stderr, "QTENV View %d: %s %dx%d items=%lld\n", index,
                        view->metaObject()->className(), view->width(), view->height(),
                        static_cast<long long>(view->items().size()));
                    view->grab().save(prefix + QString("-view%1.png").arg(index++));
                }
            }
            if (!widget->grab().save(prefix + ".png"))
                QApplication::exit(3);
            else
                QApplication::exit(0);
            return;
        }
        QApplication::exit(4);
    });
    timer->start();
}

Q_COREAPP_STARTUP_FUNCTION(scheduleCapture)
