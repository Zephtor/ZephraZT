import QtQuick 2.5
import calamares.slideshow 1.0

Presentation {
    id: presentation

    titleColor: "#ff3038"
    textColor: "#ececf1"
    fontFamily: "Noto Sans"
    arrowNavigation: false
    keyShortcutsEnabled: false
    mouseNavigation: false

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop {
                position: 0
                color: "#101116"
            }
            GradientStop {
                position: 1
                color: "#1a1016"
            }
        }
    }

    Rectangle {
        anchors.right: parent.right
        width: parent.width * 0.32
        height: parent.height
        color: "#ff1010"
        opacity: 0.035
    }

    Image {
        anchors.right: parent.right
        anchors.rightMargin: parent.width * 0.06
        anchors.verticalCenter: parent.verticalCenter
        width: Math.min(parent.width * 0.34, 340)
        height: width
        source: "zephra.svg"
        fillMode: Image.PreserveAspectFit
        opacity: 0.055
    }

    Timer {
        interval: 8000
        repeat: true
        running: presentation.activatedInCalamares
        onTriggered: presentation.goToNextSlide()
    }

    Slide {
        title: "Welcome to ZephraOS"
        centeredText: "A thoughtfully tuned desktop is being prepared for you."
        opacity: visible ? 1 : 0

        Behavior on opacity {
            NumberAnimation {
                duration: 450
                easing.type: Easing.InOutCubic
            }
        }
    }

    Slide {
        title: "Your desktop, your choice"
        centeredText: "Choose Plasma, GNOME, Xfce, Cinnamon, MATE, or LXQt, then add optional software."
        opacity: visible ? 1 : 0

        Behavior on opacity {
            NumberAnimation {
                duration: 450
                easing.type: Easing.InOutCubic
            }
        }
    }

    Slide {
        title: "Almost ready"
        centeredText: "When installation finishes, restart and remove the installation media."
        opacity: visible ? 1 : 0

        Behavior on opacity {
            NumberAnimation {
                duration: 450
                easing.type: Easing.InOutCubic
            }
        }
    }

    function onActivate() {
        presentation.currentSlide = 0
    }
}
